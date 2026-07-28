package main

import (
	"encoding/json"
	"io"
	"log/slog"
	"net/http"
	"os"
	"strconv"
	"time"

	"github.com/sentinel/ingestion/internal/redisclient"
)

const (
	reviewJobsListKey  = "review_jobs"
	deliveryKeyPrefix  = "webhook:delivery:"
	defaultDedupTTL    = 24 * time.Hour
	maxWebhookBodySize = 5 << 20 // 5MB
)

type server struct {
	logger        *slog.Logger
	webhookSecret string
	redis         *redisclient.Client
	dedupTTL      time.Duration
}

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	slog.SetDefault(logger)

	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}

	webhookSecret := os.Getenv("GITHUB_WEBHOOK_SECRET")
	if webhookSecret == "" {
		logger.Error("GITHUB_WEBHOOK_SECRET is not set; refusing to start")
		os.Exit(1)
	}

	redisURL := os.Getenv("REDIS_URL")
	if redisURL == "" {
		logger.Error("REDIS_URL is not set; refusing to start")
		os.Exit(1)
	}

	dedupTTL := defaultDedupTTL
	if raw := os.Getenv("DEDUP_TTL_SECONDS"); raw != "" {
		seconds, err := strconv.Atoi(raw)
		if err != nil || seconds <= 0 {
			logger.Error("invalid DEDUP_TTL_SECONDS, must be a positive integer", "value", raw)
			os.Exit(1)
		}
		dedupTTL = time.Duration(seconds) * time.Second
	}

	redisClient, err := redisclient.New(redisURL)
	if err != nil {
		logger.Error("failed to configure redis client", "error", err)
		os.Exit(1)
	}
	defer redisClient.Close()

	s := &server{
		logger:        logger,
		webhookSecret: webhookSecret,
		redis:         redisClient,
		dedupTTL:      dedupTTL,
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/health", s.handleHealth)
	mux.HandleFunc("/webhook", s.handleWebhook)

	addr := ":" + port
	logger.Info("ingestion service starting", "addr", addr)
	if err := http.ListenAndServe(addr, mux); err != nil {
		logger.Error("server exited", "error", err)
		os.Exit(1)
	}
}

func (s *server) handleHealth(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	w.Write([]byte(`{"status":"ok"}`))
}

func (s *server) handleWebhook(w http.ResponseWriter, r *http.Request) {
	logger := s.logger
	if r.Method != http.MethodPost {
		w.Header().Set("Allow", http.MethodPost)
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}

	r.Body = http.MaxBytesReader(w, r.Body, maxWebhookBodySize)
	body, err := io.ReadAll(r.Body)
	if err != nil {
		logger.Warn("failed to read webhook body", "error", err)
		http.Error(w, "failed to read body", http.StatusBadRequest)
		return
	}
	defer r.Body.Close()

	signature := r.Header.Get("X-Hub-Signature-256")
	if !verifySignature(s.webhookSecret, body, signature) {
		logger.Warn("rejected webhook with invalid signature")
		http.Error(w, "invalid signature", http.StatusUnauthorized)
		return
	}

	eventType := r.Header.Get("X-GitHub-Event")
	deliveryID := r.Header.Get("X-GitHub-Delivery")
	logger = logger.With("event_type", eventType, "delivery_id", deliveryID)

	if eventType != eventTypePullRequest {
		logger.Info("ignoring unsupported event type")
		respondJSON(w, http.StatusOK, map[string]string{"status": "ignored", "reason": "unsupported event type"})
		return
	}

	if deliveryID == "" {
		logger.Warn("missing X-GitHub-Delivery header")
		http.Error(w, "missing X-GitHub-Delivery header", http.StatusBadRequest)
		return
	}

	isNew, err := s.redis.SetNX(deliveryKeyPrefix+deliveryID, "1", s.dedupTTL)
	if err != nil {
		logger.Error("redis dedup check failed", "error", err)
		http.Error(w, "internal error", http.StatusInternalServerError)
		return
	}
	if !isNew {
		logger.Info("ignoring duplicate delivery")
		respondJSON(w, http.StatusOK, map[string]string{"status": "ignored", "reason": "duplicate delivery"})
		return
	}

	var event pullRequestEvent
	if err := json.Unmarshal(body, &event); err != nil {
		logger.Warn("failed to parse pull_request payload", "error", err)
		http.Error(w, "invalid payload", http.StatusBadRequest)
		return
	}
	logger = logger.With("action", event.Action, "pr_number", event.Number)

	if !event.isReviewableAction() {
		logger.Info("ignoring non-reviewable action")
		respondJSON(w, http.StatusOK, map[string]string{"status": "ignored", "reason": "action not reviewable"})
		return
	}

	job := newReviewJob(event)
	jobBytes, err := json.Marshal(job)
	if err != nil {
		logger.Error("failed to marshal review job", "error", err)
		http.Error(w, "internal error", http.StatusInternalServerError)
		return
	}

	if err := s.redis.LPush(reviewJobsListKey, string(jobBytes)); err != nil {
		logger.Error("failed to enqueue review job", "error", err)
		// Roll back the dedup key so GitHub's retry of this same delivery
		// isn't mistaken for a duplicate and silently dropped.
		if delErr := s.redis.Del(deliveryKeyPrefix + deliveryID); delErr != nil {
			logger.Error("failed to roll back dedup key after enqueue failure", "error", delErr)
		}
		http.Error(w, "internal error", http.StatusInternalServerError)
		return
	}

	logger.Info("queued review job",
		"repo_owner", job.RepoOwner,
		"repo_name", job.RepoName,
		"commit_sha", job.CommitSHA,
	)
	respondJSON(w, http.StatusAccepted, map[string]string{"status": "queued"})
}

func respondJSON(w http.ResponseWriter, status int, body map[string]string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}
