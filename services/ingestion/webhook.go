package main

const (
	eventTypePullRequest = "pull_request"

	actionOpened      = "opened"
	actionSynchronize = "synchronize"
)

// pullRequestEvent captures the subset of GitHub's pull_request webhook
// payload needed to enqueue a review job.
// https://docs.github.com/en/webhooks/webhook-events-and-payloads#pull_request
type pullRequestEvent struct {
	Action      string `json:"action"`
	Number      int    `json:"number"`
	PullRequest struct {
		Head struct {
			SHA string `json:"sha"`
		} `json:"head"`
	} `json:"pull_request"`
	Repository struct {
		Name  string `json:"name"`
		Owner struct {
			Login string `json:"login"`
		} `json:"owner"`
	} `json:"repository"`
}

func (e pullRequestEvent) isReviewableAction() bool {
	return e.Action == actionOpened || e.Action == actionSynchronize
}

// reviewJob is the payload LPUSHed onto the "review_jobs" Redis list.
type reviewJob struct {
	RepoOwner string `json:"repo_owner"`
	RepoName  string `json:"repo_name"`
	PRNumber  int    `json:"pr_number"`
	CommitSHA string `json:"commit_sha"`
}

func newReviewJob(e pullRequestEvent) reviewJob {
	return reviewJob{
		RepoOwner: e.Repository.Owner.Login,
		RepoName:  e.Repository.Name,
		PRNumber:  e.Number,
		CommitSHA: e.PullRequest.Head.SHA,
	}
}
