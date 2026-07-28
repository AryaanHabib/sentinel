package redisclient

import (
	"bufio"
	"fmt"
	"io"
	"net"
	"strconv"
	"testing"
	"time"
)

// readCommand reads one RESP array-of-bulk-strings command, mirroring what
// encodeCommand produces on the client side.
func readCommand(r *bufio.Reader) ([]string, error) {
	line, err := readLine(r)
	if err != nil {
		return nil, err
	}
	if len(line) == 0 || line[0] != '*' {
		return nil, fmt.Errorf("expected array header, got %q", line)
	}
	n, err := strconv.Atoi(line[1:])
	if err != nil {
		return nil, err
	}

	args := make([]string, 0, n)
	for i := 0; i < n; i++ {
		hdr, err := readLine(r)
		if err != nil {
			return nil, err
		}
		if len(hdr) == 0 || hdr[0] != '$' {
			return nil, fmt.Errorf("expected bulk header, got %q", hdr)
		}
		l, err := strconv.Atoi(hdr[1:])
		if err != nil {
			return nil, err
		}
		buf := make([]byte, l+2)
		if _, err := io.ReadFull(r, buf); err != nil {
			return nil, err
		}
		args = append(args, string(buf[:l]))
	}
	return args, nil
}

// fakeRedisServer accepts a single connection and answers each command with
// the next reply from replies, in order.
func fakeRedisServer(t *testing.T, replies []string) string {
	t.Helper()

	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("listen: %v", err)
	}
	t.Cleanup(func() { ln.Close() })

	go func() {
		conn, err := ln.Accept()
		if err != nil {
			return
		}
		defer conn.Close()
		r := bufio.NewReader(conn)
		for _, reply := range replies {
			if _, err := readCommand(r); err != nil {
				return
			}
			if _, err := conn.Write([]byte(reply)); err != nil {
				return
			}
		}
	}()

	return ln.Addr().String()
}

func TestClientSetNXAndLPush(t *testing.T) {
	addr := fakeRedisServer(t, []string{
		"+OK\r\n",   // SET NX EX for a fresh delivery ID
		"$-1\r\n",   // SET NX EX for a duplicate delivery ID
		":1\r\n",    // LPUSH review_jobs
		":1\r\n",    // DEL (dedup key rollback)
		"+PONG\r\n", // PING
	})

	c, err := New("redis://" + addr + "/0")
	if err != nil {
		t.Fatalf("New: %v", err)
	}
	defer c.Close()

	set, err := c.SetNX("webhook:delivery:abc", "1", time.Minute)
	if err != nil {
		t.Fatalf("SetNX (fresh): %v", err)
	}
	if !set {
		t.Errorf("SetNX (fresh) = false, want true")
	}

	set, err = c.SetNX("webhook:delivery:abc", "1", time.Minute)
	if err != nil {
		t.Fatalf("SetNX (duplicate): %v", err)
	}
	if set {
		t.Errorf("SetNX (duplicate) = true, want false")
	}

	if err := c.LPush("review_jobs", `{"repo_owner":"acme"}`); err != nil {
		t.Fatalf("LPush: %v", err)
	}

	if err := c.Del("webhook:delivery:abc"); err != nil {
		t.Fatalf("Del: %v", err)
	}

	if err := c.Ping(); err != nil {
		t.Fatalf("Ping: %v", err)
	}
}

func TestNewParsesURL(t *testing.T) {
	tests := []struct {
		url      string
		wantAddr string
		wantDB   int
		wantPass string
	}{
		{"redis://localhost:6379/0", "localhost:6379", 0, ""},
		{"redis://localhost:6379/3", "localhost:6379", 3, ""},
		{"redis://:secret@localhost:6379/1", "localhost:6379", 1, "secret"},
		{"redis://redis/0", "redis:6379", 0, ""},
	}

	for _, tt := range tests {
		c, err := New(tt.url)
		if err != nil {
			t.Fatalf("New(%q): %v", tt.url, err)
		}
		if c.addr != tt.wantAddr {
			t.Errorf("New(%q).addr = %q, want %q", tt.url, c.addr, tt.wantAddr)
		}
		if c.db != tt.wantDB {
			t.Errorf("New(%q).db = %d, want %d", tt.url, c.db, tt.wantDB)
		}
		if c.password != tt.wantPass {
			t.Errorf("New(%q).password = %q, want %q", tt.url, c.password, tt.wantPass)
		}
	}
}
