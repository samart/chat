package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"example.com/claudecli/claude"
)

// The test binary doubles as a scripted fake CLI, as in package claude.
func TestMain(m *testing.M) {
	if sc := os.Getenv("CHATDEMO_FAKE"); sc != "" {
		fakeCLI(sc)
		return
	}
	os.Exit(m.Run())
}

func fakeCLI(scenario string) {
	rec, _ := os.Create(os.Getenv("CHATDEMO_RECORD"))
	defer rec.Close()
	ask := func(id, cmd, extra string) {
		fmt.Printf(`{"type":"control_request","request_id":%q,"request":{"subtype":"can_use_tool","tool_name":"Bash","input":{"command":%q},"tool_use_id":"t"%s}}`+"\n", id, cmd, extra)
	}
	const result = `{"type":"result","subtype":"success","is_error":false,"num_turns":1,"result":"done"}`
	in := bufio.NewScanner(os.Stdin)
	for in.Scan() {
		fmt.Fprintln(rec, in.Text())
		var f struct {
			Type      string `json:"type"`
			RequestID string `json:"request_id"`
		}
		_ = json.Unmarshal(in.Bytes(), &f)
		switch f.Type {
		case "control_request":
			fmt.Printf(`{"type":"control_response","response":{"subtype":"success","request_id":%q,"response":{}}}`+"\n", f.RequestID)
		case "control_response":
			fmt.Println(`{"type":"answered"}`)
		case "user":
			switch scenario {
			case "late": // the request comes after the turn has ended
				fmt.Println(result)
				time.Sleep(50 * time.Millisecond)
				ask("late1", "curl x", `,"non_blocking":true,"auto_mode_unchecked":true`)
			case "two":
				ask("p1", "one", "")
				ask("p2", "two", "")
			case "withdrawn":
				ask("p1", "one", "")
				time.Sleep(50 * time.Millisecond)
				fmt.Println(`{"type":"control_cancel_request","request_id":"p1"}`)
			case "unchecked":
				fmt.Println(`{"type":"result","subtype":"success","is_error":true,"num_turns":1,"result":"All done.","permission_denials":[{"tool_name":"Bash","tool_use_id":"t0","tool_input":{"command":"x"},"auto_mode_unchecked":"no_verdict"}]}`)
			case "apierror":
				fmt.Println(`{"type":"result","subtype":"success","is_error":true,"api_error_status":529,"num_turns":1,"result":"API Error: overloaded"}`)
			}
		}
	}
}

// screen collects the demo's output and lets a test wait for text on it.
type screen struct {
	mu  sync.Mutex
	buf bytes.Buffer
	pos int
}

func (s *screen) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.Write(p)
}

func (s *screen) text() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.String()
}

// waitFor blocks until want appears after the previous match.
func (s *screen) waitFor(t *testing.T, want string) {
	t.Helper()
	for deadline := time.Now().Add(10 * time.Second); time.Now().Before(deadline); time.Sleep(5 * time.Millisecond) {
		s.mu.Lock()
		i := strings.Index(s.buf.String()[s.pos:], want)
		if i >= 0 {
			s.pos += i + len(want)
		}
		s.mu.Unlock()
		if i >= 0 {
			return
		}
	}
	t.Fatalf("never saw %q; screen:\n%s", want, s.text())
}

// chat starts the demo on a scenario. finish quits it and returns what the
// fake CLI received after initialize, and everything on the screen.
func chat(t *testing.T, scenario string) (typeLine func(string), scr *screen, finish func() ([]string, string)) {
	t.Helper()
	rec := filepath.Join(t.TempDir(), "stdin.ndjson")
	pr, pw := io.Pipe()
	scr = &screen{}
	ended := make(chan error, 1)
	go func() {
		ended <- run(context.Background(), claude.Options{
			PathToClaudeCodeExecutable: os.Args[0],
			Env:                        map[string]string{"CHATDEMO_FAKE": scenario, "CHATDEMO_RECORD": rec, "PATH": os.Getenv("PATH")},
		}, pr, scr)
	}()
	typeLine = func(s string) { fmt.Fprintln(pw, s) }
	scr.waitFor(t, "> ")
	return typeLine, scr, func() ([]string, string) {
		typeLine("/quit")
		if err := <-ended; err != nil {
			t.Fatal(err)
		}
		pw.Close()
		b, err := os.ReadFile(rec)
		if err != nil {
			t.Fatal(err)
		}
		return strings.Split(strings.TrimSpace(string(b)), "\n")[1:], scr.text()
	}
}

func TestLateApprovalGetsTheTypedLine(t *testing.T) {
	typeLine, scr, finish := chat(t, "late")
	typeLine("hi")
	scr.waitFor(t, "Claude is not waiting")
	scr.waitFor(t, "auto mode could not check this action")
	scr.waitFor(t, "Allow?")
	typeLine("y")
	scr.waitFor(t, "answered")
	got, _ := finish()
	if len(got) != 2 || !strings.Contains(got[1], `"request_id":"late1"`) || !strings.Contains(got[1], `"behavior":"allow"`) {
		t.Fatalf("the CLI received:\n%s", strings.Join(got, "\n"))
	}
}

func TestTwoApprovalsAreAnsweredInOrder(t *testing.T) {
	typeLine, scr, finish := chat(t, "two")
	typeLine("hi")
	scr.waitFor(t, "Allow?")
	first := scr.text()
	typeLine("y")
	scr.waitFor(t, "Allow?")
	typeLine("use make instead")
	scr.waitFor(t, "answered")
	scr.waitFor(t, "answered")
	got, _ := finish()
	all := strings.Join(got[1:], "\n")
	// The two requests are handled on their own goroutines, so either can be first on screen.
	a, b := "one", "two"
	if !strings.Contains(first, `"one"`) {
		a, b = b, a
	}
	if len(got) != 3 || !strings.Contains(all, `"behavior":"allow","updatedInput":{"command":"`+a+`"}`) || !strings.Contains(all, `"message":"use make instead"`) {
		t.Fatalf("first %q then %q; the CLI received:\n%s", a, b, all)
	}
}

func TestWithdrawnApprovalReleasesTheInput(t *testing.T) {
	typeLine, scr, finish := chat(t, "withdrawn")
	typeLine("hi")
	scr.waitFor(t, "request cancelled")
	scr.waitFor(t, "answered")
	typeLine("next message")
	scr.waitFor(t, "Allow?")
	got, _ := finish()
	if !strings.Contains(strings.Join(got, "\n"), `"text":"next message"`) {
		t.Fatalf("the CLI received:\n%s", strings.Join(got, "\n"))
	}
}

func TestResultLines(t *testing.T) {
	for scenario, want := range map[string]string{
		"unchecked": "not run, auto mode could not check it: Bash",
		"apierror":  "error (success): API Error: overloaded",
	} {
		t.Run(scenario, func(t *testing.T) {
			typeLine, scr, finish := chat(t, scenario)
			typeLine("hi")
			scr.waitFor(t, want)
			if _, text := finish(); scenario == "unchecked" && strings.Contains(text, "error (") {
				t.Errorf("a finished reply is shown as an error:\n%s", text)
			}
		})
	}
}
