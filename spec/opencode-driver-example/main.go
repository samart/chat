// A minimal OpenCode 2.6.3 driver: one private server, one session, one streamed turn.
// usage: driver <opencode-binary> <project-dir> <state-dir> <base-url> <model> <prompt>
package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

type Server struct {
	cmd            *exec.Cmd
	stdin          io.WriteCloser
	base, password string
}

// Start launches a private server. config becomes OPENCODE_CONFIG_CONTENT: never put a secret in it,
// because the model's shell commands inherit this environment (see section 5.1).
func Start(bin, stateDir string, config any) (*Server, error) {
	secret := make([]byte, 24)
	if _, err := rand.Read(secret); err != nil {
		return nil, err
	}
	s := &Server{password: hex.EncodeToString(secret)}
	inline, err := json.Marshal(config)
	if err != nil {
		return nil, err
	}
	s.cmd = exec.Command(bin, "serve", "--stdio", "--port", "0")
	s.cmd.Dir = stateDir
	for _, kv := range os.Environ() { // drop the user's own OPENCODE_* settings
		if !strings.HasPrefix(kv, "OPENCODE") {
			s.cmd.Env = append(s.cmd.Env, kv)
		}
	}
	s.cmd.Env = append(s.cmd.Env,
		"OPENCODE_PASSWORD="+s.password,
		"OPENCODE_CLIENT=example-driver",
		"OPENCODE_DB="+filepath.Join(stateDir, "opencode.db"),
		"OPENCODE_CONFIG_DIR="+filepath.Join(stateDir, "config"),
		"OPENCODE_CONFIG_CONTENT="+string(inline),
		"OPENCODE_DISABLE_PROJECT_CONFIG=1",
		"OPENCODE_DISABLE_AUTOUPDATE=1",
		"OPENCODE_DISABLE_FREE_MODELS=1",
		"OPENCODE_DISABLE_MODELS_FETCH=1",
	)
	if s.stdin, err = s.cmd.StdinPipe(); err != nil {
		return nil, err
	}
	out, err := s.cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	if err = s.cmd.Start(); err != nil {
		return nil, err
	}
	ready := make(chan string, 1)
	go func() {
		r := bufio.NewReader(out)
		line, _ := r.ReadString('\n')
		ready <- line
		io.Copy(io.Discard, r) // keep draining, or the server can block
	}()
	var first struct {
		URL string `json:"url"`
	}
	select {
	case line := <-ready:
		if json.Unmarshal([]byte(line), &first) != nil || first.URL == "" {
			s.Stop()
			return nil, fmt.Errorf("unexpected first line %q", line)
		}
	case <-time.After(30 * time.Second):
		s.Stop()
		return nil, errors.New("server did not start")
	}
	s.base = first.URL
	return s, nil
}

// Stop closes stdin, which ends the server, and escalates if it hangs. Interrupt running sessions first.
func (s *Server) Stop() {
	s.stdin.Close()
	done := make(chan struct{})
	go func() { s.cmd.Wait(); close(done) }()
	for _, sig := range []os.Signal{syscall.SIGTERM, syscall.SIGKILL} {
		select {
		case <-done:
			return
		case <-time.After(5 * time.Second):
			s.cmd.Process.Signal(sig)
		}
	}
	<-done
}

type APIError struct {
	Status int
	Tag    string `json:"_tag"` // API errors
	Code   string `json:"code"` // 503 while starting or stopping
	Msg    string `json:"message"`
}

func (e *APIError) Error() string {
	return fmt.Sprintf("HTTP %d %s%s: %s", e.Status, e.Tag, e.Code, e.Msg)
}

// Call sends one request. Most replies wrap the result in {"data": …}; 204 has no body.
func (s *Server) Call(ctx context.Context, method, path string, body, out any) error {
	var rd io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			return err
		}
		rd = bytes.NewReader(b)
	}
	req, err := http.NewRequestWithContext(ctx, method, s.base+path, rd)
	if err != nil {
		return err
	}
	req.SetBasicAuth("opencode", s.password)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	raw, err := io.ReadAll(res.Body)
	if err != nil {
		return err
	}
	if res.StatusCode >= 300 {
		e := &APIError{Status: res.StatusCode}
		json.Unmarshal(raw, e) // the body may be empty
		return e
	}
	if out == nil || len(raw) == 0 {
		return nil
	}
	return json.Unmarshal(raw, out)
}

type Event struct {
	ID       string          `json:"id"`
	Type     string          `json:"type"`
	Data     json.RawMessage `json:"data"`
	Location *struct {
		Directory string `json:"directory"`
	} `json:"location"`
}

// Events streams /api/event until the connection ends or stays silent for 45 seconds; then the channel closes.
func (s *Server) Events(ctx context.Context) (<-chan Event, error) {
	ctx, cancel := context.WithCancel(ctx)
	req, err := http.NewRequestWithContext(ctx, "GET", s.base+"/api/event", nil)
	if err != nil {
		cancel()
		return nil, err
	}
	req.SetBasicAuth("opencode", s.password)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		cancel()
		return nil, err
	}
	if res.StatusCode != 200 {
		res.Body.Close()
		cancel()
		return nil, &APIError{Status: res.StatusCode}
	}
	ch := make(chan Event, 1024)
	go func() {
		defer close(ch)
		defer cancel()
		defer res.Body.Close()
		silence := time.AfterFunc(45*time.Second, cancel) // heartbeats come every 15 s
		defer silence.Stop()
		r := bufio.NewReader(res.Body) // not bufio.Scanner: one line can be many megabytes
		for {
			line, err := r.ReadBytes('\n')
			if err != nil {
				return
			}
			silence.Reset(45 * time.Second)
			data, ok := bytes.CutPrefix(line, []byte("data:"))
			if !ok {
				continue // blank line or ": heartbeat"
			}
			var e Event
			if json.Unmarshal(data, &e) != nil {
				continue
			}
			select {
			case ch <- e:
			case <-ctx.Done():
				return
			}
		}
	}()
	return ch, nil
}

func run(bin, project, state, baseURL, model, text string) error {
	ctx := context.Background()
	ask := []map[string]string{{"action": "shell", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "*", "effect": "ask"}}
	srv, err := Start(bin, state, map[string]any{
		"model": "local/" + model, "update": "disable", "share": "disabled", "automations": false,
		"plugins": []string{"-opencode.provider.ollama", "-opencode.provider.lmstudio", "-opencode.provider.vllm", "-opencode.provider.litellm", "-opencode.provider.bifrost"},
		"policies": []map[string]string{
			{"action": "provider.use", "resource": "*", "effect": "deny"},
			{"action": "provider.use", "resource": "local", "effect": "allow"}},
		"providers": map[string]any{"local": map[string]any{
			"name": "Local", "package": "@opencode/ai/providers/openai-compatible",
			"settings": map[string]any{"baseURL": baseURL, "apiKey": "none"},
			"models": map[string]any{model: map[string]any{
				"limit":        map[string]int{"context": 100000, "output": 8000},
				"capabilities": map[string]any{"tools": true, "input": []string{"text"}, "output": []string{"text"}}}}}},
		"agents": map[string]any{
			"build": map[string]any{"permissions": ask}, "general": map[string]any{"permissions": ask},
			"plan": map[string]any{"permissions": ask[:1]}, "explore": map[string]any{"permissions": ask[:1]}},
	})
	if err != nil {
		return err
	}
	defer srv.Stop()

	var info struct{ Version string }
	if err := srv.Call(ctx, "GET", "/api/info", nil, &info); err != nil {
		return err
	}
	if info.Version != "2.6.3" {
		fmt.Fprintln(os.Stderr, "warning: untested OpenCode version", info.Version)
	}

	events, err := srv.Events(ctx)
	if err != nil {
		return err
	}
	if e, ok := <-events; !ok || e.Type != "server.connected" {
		return errors.New("no server.connected")
	}

	var ses struct{ Data struct{ ID string } }
	if err := srv.Call(ctx, "POST", "/api/session", map[string]any{"location": map[string]string{"directory": project}}, &ses); err != nil {
		return err
	}
	session := "/api/session/" + ses.Data.ID
	if err := srv.Call(ctx, "PUT", session+"/environment", shellEnv(), nil); err != nil {
		return err
	}
	if err := srv.Call(ctx, "POST", session+"/prompt", map[string]any{"text": text}, nil); err != nil {
		return err
	}

	tools := map[string]string{} // assistantMessageID+id → name; only input.started carries the name
	for e := range events {
		var d struct {
			SessionID, AssistantMessageID, ID, Name, Delta, Action, Reason string
			Resources                                                      []string
			Input                                                          json.RawMessage
			Error                                                          *struct{ Type, Message string }
			Metadata                                                       struct{ Required bool }
			Form                                                           *struct{ ID, SessionID string }
		}
		json.Unmarshal(e.Data, &d) // a type mismatch on an event we don't use is harmless
		mine := d.SessionID == ses.Data.ID
		switch e.Type {
		case "session.created": // subagents don't inherit the environment set above
			if !mine {
				if err := srv.Call(ctx, "PUT", "/api/session/"+d.SessionID+"/environment", shellEnv(), nil); err != nil {
					return err
				}
			}
		case "session.text.delta":
			if mine {
				fmt.Print(d.Delta)
			}
		case "session.tool.input.started":
			tools[d.AssistantMessageID+d.ID] = d.Name
		case "session.tool.called":
			fmt.Printf("\n[%s %s]\n", tools[d.AssistantMessageID+d.ID], d.Input)
		case "session.tool.failed":
			fmt.Printf("\n[%s failed: %s]\n", tools[d.AssistantMessageID+d.ID], d.Error.Message)
		case "permission.asked": // for any session on this server: subagents ask under their own id
			reply := map[string]string{"decision": "once"} // a real host asks the user here
			fmt.Printf("\n[allowed once: %s %v]\n", d.Action, d.Resources)
			if err := srv.Call(ctx, "POST", "/api/session/"+d.SessionID+"/permission/"+d.ID+"/reply", reply, nil); err != nil {
				return err
			}
		case "form.created": // this sample has no UI for questions, so it declines and lets the model go on
			u := "/api/session/" + d.Form.SessionID + "/form/" + d.Form.ID + "?message=No+one+can+answer"
			if d.Form.SessionID == "global" && e.Location != nil {
				u += "&location%5Bdirectory%5D=" + urlQuery(e.Location.Directory)
			}
			if err := srv.Call(ctx, "DELETE", u, nil, nil); err != nil {
				return err
			}
		case "session.execution.succeeded", "session.execution.failed", "session.execution.interrupted":
			if !mine {
				continue
			}
			fmt.Printf("\n[%s]\n", strings.TrimPrefix(e.Type, "session.execution."))
			if d.Error != nil {
				return fmt.Errorf("%s: %s", d.Error.Type, d.Error.Message)
			}
			return nil
		}
	}
	return errors.New("event stream closed: reconnect and re-read, see section 3.5")
}

// shellEnv is what the model's shell commands may see, in place of the server's own environment.
func shellEnv() map[string]any {
	vars := map[string]string{}
	for _, k := range []string{"HOME", "PATH", "USER", "SHELL", "LANG", "TMPDIR"} {
		if v, ok := os.LookupEnv(k); ok {
			vars[k] = v
		}
	}
	return map[string]any{"variables": vars}
}

func urlQuery(s string) string {
	return strings.NewReplacer("%", "%25", "&", "%26", "+", "%2B", " ", "%20", "#", "%23").Replace(s)
}

func main() {
	if len(os.Args) != 7 {
		fmt.Fprintln(os.Stderr, "usage: driver <opencode-binary> <project-dir> <state-dir> <base-url> <model> <prompt>")
		os.Exit(2)
	}
	a := os.Args[1:]
	if err := run(a[0], a[1], a[2], a[3], a[4], a[5]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
