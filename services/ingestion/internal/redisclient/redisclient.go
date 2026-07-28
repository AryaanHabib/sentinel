// Package redisclient is a minimal Redis client implementing just the RESP
// commands this service needs (SET NX EX, LPUSH, PING). It avoids pulling in
// a full Redis driver for a handful of operations.
package redisclient

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"net"
	"net/url"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Client is a Redis client safe for concurrent use. It holds a single
// connection guarded by a mutex and reconnects lazily after any I/O error.
type Client struct {
	addr        string
	password    string
	db          int
	dialTimeout time.Duration
	ioTimeout   time.Duration

	mu   sync.Mutex
	conn net.Conn
	r    *bufio.Reader
}

// New parses a redis:// URL such as "redis://:password@host:6379/0" and
// returns a Client. The TCP connection is established lazily on first use.
func New(rawURL string) (*Client, error) {
	u, err := url.Parse(rawURL)
	if err != nil {
		return nil, fmt.Errorf("parse redis url: %w", err)
	}
	if u.Scheme != "redis" && u.Scheme != "rediss" {
		return nil, fmt.Errorf("unsupported redis url scheme %q", u.Scheme)
	}

	addr := u.Host
	if !strings.Contains(addr, ":") {
		addr += ":6379"
	}

	password := ""
	if u.User != nil {
		if p, ok := u.User.Password(); ok {
			password = p
		} else if name := u.User.Username(); name != "" {
			password = name
		}
	}

	db := 0
	if path := strings.TrimPrefix(u.Path, "/"); path != "" {
		db, err = strconv.Atoi(path)
		if err != nil {
			return nil, fmt.Errorf("parse redis db from url path %q: %w", u.Path, err)
		}
	}

	return &Client{
		addr:        addr,
		password:    password,
		db:          db,
		dialTimeout: 5 * time.Second,
		ioTimeout:   5 * time.Second,
	}, nil
}

// Close closes the underlying connection, if one is open.
func (c *Client) Close() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.conn == nil {
		return nil
	}
	err := c.conn.Close()
	c.conn = nil
	c.r = nil
	return err
}

// Ping verifies connectivity to the Redis server.
func (c *Client) Ping() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	_, err := c.doLocked("PING")
	return err
}

// SetNX sets key to value with the given TTL, only if key does not already
// exist (Redis SET ... NX EX). It returns true if the key was newly set,
// and false if the key already existed (i.e. this is a duplicate).
func (c *Client) SetNX(key, value string, ttl time.Duration) (bool, error) {
	c.mu.Lock()
	defer c.mu.Unlock()

	seconds := int64(ttl.Seconds())
	if seconds < 1 {
		seconds = 1
	}

	reply, err := c.doLocked("SET", key, value, "NX", "EX", strconv.FormatInt(seconds, 10))
	if err != nil {
		return false, err
	}
	// Redis replies with a nil bulk string when NX prevented the write
	// because the key already existed.
	return reply != nil, nil
}

// LPush pushes value onto the head of the list stored at key.
func (c *Client) LPush(key, value string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	_, err := c.doLocked("LPUSH", key, value)
	return err
}

// Del deletes key, if it exists.
func (c *Client) Del(key string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	_, err := c.doLocked("DEL", key)
	return err
}

func (c *Client) connectLocked() error {
	conn, err := net.DialTimeout("tcp", c.addr, c.dialTimeout)
	if err != nil {
		return fmt.Errorf("dial redis at %s: %w", c.addr, err)
	}
	c.conn = conn
	c.r = bufio.NewReader(conn)

	if c.password != "" {
		if _, err := c.doLocked("AUTH", c.password); err != nil {
			c.closeLocked()
			return fmt.Errorf("redis auth: %w", err)
		}
	}
	if c.db != 0 {
		if _, err := c.doLocked("SELECT", strconv.Itoa(c.db)); err != nil {
			c.closeLocked()
			return fmt.Errorf("redis select db %d: %w", c.db, err)
		}
	}
	return nil
}

func (c *Client) closeLocked() {
	if c.conn != nil {
		c.conn.Close()
		c.conn = nil
		c.r = nil
	}
}

// doLocked sends a command and returns its parsed reply. Callers must hold
// c.mu. On any I/O error the connection is torn down so the next call
// reconnects from scratch.
func (c *Client) doLocked(args ...string) (interface{}, error) {
	if c.conn == nil {
		if err := c.connectLocked(); err != nil {
			return nil, err
		}
	}

	if err := c.conn.SetDeadline(time.Now().Add(c.ioTimeout)); err != nil {
		c.closeLocked()
		return nil, fmt.Errorf("set redis conn deadline: %w", err)
	}

	if _, err := c.conn.Write(encodeCommand(args)); err != nil {
		c.closeLocked()
		return nil, fmt.Errorf("write redis command: %w", err)
	}

	reply, err := readReply(c.r)
	if err != nil {
		c.closeLocked()
		return nil, fmt.Errorf("read redis reply: %w", err)
	}
	if redisErr, ok := reply.(redisError); ok {
		return nil, fmt.Errorf("redis error: %s", string(redisErr))
	}
	return reply, nil
}

func encodeCommand(args []string) []byte {
	var b strings.Builder
	fmt.Fprintf(&b, "*%d\r\n", len(args))
	for _, a := range args {
		fmt.Fprintf(&b, "$%d\r\n%s\r\n", len(a), a)
	}
	return []byte(b.String())
}

type redisError string

// readReply reads a single RESP reply. Supported types: simple strings (+),
// errors (-), integers (:), and bulk strings ($, including nil as "$-1").
// Arrays are not needed by any command this client issues.
func readReply(r *bufio.Reader) (interface{}, error) {
	line, err := readLine(r)
	if err != nil {
		return nil, err
	}
	if len(line) == 0 {
		return nil, errors.New("empty redis reply line")
	}

	switch line[0] {
	case '+':
		return line[1:], nil
	case '-':
		return redisError(line[1:]), nil
	case ':':
		n, err := strconv.ParseInt(line[1:], 10, 64)
		if err != nil {
			return nil, fmt.Errorf("parse integer reply: %w", err)
		}
		return n, nil
	case '$':
		n, err := strconv.Atoi(line[1:])
		if err != nil {
			return nil, fmt.Errorf("parse bulk length: %w", err)
		}
		if n < 0 {
			return nil, nil // nil bulk string
		}
		buf := make([]byte, n+2) // payload plus trailing \r\n
		if _, err := io.ReadFull(r, buf); err != nil {
			return nil, fmt.Errorf("read bulk payload: %w", err)
		}
		return string(buf[:n]), nil
	default:
		return nil, fmt.Errorf("unsupported redis reply type %q", line[0])
	}
}

func readLine(r *bufio.Reader) (string, error) {
	line, err := r.ReadString('\n')
	if err != nil {
		return "", err
	}
	return strings.TrimRight(line, "\r\n"), nil
}
