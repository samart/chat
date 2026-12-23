// Command chatdemo is a minimal terminal chat built on package claude. It
// shows the pieces a real host needs: one long-lived CLI process, streaming
// text, tool approvals, interrupt and model switching.
//
//	go run ./cmd/chatdemo -bin /path/to/claude [-cli-version 2.1.311] [-cwd dir] [-resume id] [-model opus]
//
// Type a message and press Enter. Commands: /stop (interrupt), /model <name>,
// /mode <mode>, /quit. Anything else starting with "/" is sent to the CLI as
// a slash command. While an approval is waiting, the next line answers it;
// only /stop and /quit still act as commands.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"strings"
	"time"

	"example.com/claudecli/claude"
)

func main() {
	bin := flag.String("bin", "claude", "path to the claude CLI")
	version := flag.String("cli-version", claude.TargetCLIVersion, "version of that CLI; selects the protocol profile")
	cwd := flag.String("cwd", ".", "working directory for the session")
	resume := flag.String("resume", "", "session id to resume")
	model := flag.String("model", "", "model alias or id")
	flag.Parse()

	profile, err := claude.ProfileFor(*version)
	if err != nil {
		fmt.Fprintln(os.Stderr, "chatdemo:", err)
		os.Exit(1)
	}
	err = run(context.Background(), claude.Options{
		Profile:                    profile,
		PathToClaudeCodeExecutable: *bin,
		Cwd:                        *cwd,
		Resume:                     *resume,
		Model:                      *model,
		IncludePartialMessages:     true,
		SystemPrompt:               claude.PresetSystemPrompt(""),
		SettingSources:             []string{"user", "project", "local"},
		InitializeTimeout:          60 * time.Second,
		Stderr:                     func(s string) { fmt.Fprint(os.Stderr, dim(s)) },
	}, os.Stdin, os.Stdout)
	if err != nil {
		fmt.Fprintln(os.Stderr, "chatdemo:", err)
		os.Exit(1)
	}
}

// ask is one approval waiting for the person. The CLI can send several at
// once, and can send one after the turn has ended.
type ask struct {
	ctx   context.Context // ends when the CLI withdraws the request
	req   claude.PermissionRequest
	reply chan *claude.PermissionResult
}

// run is the chat loop. It is the only reader of typed lines, so a line can
// never go to the chat when an approval is waiting for it.
func run(ctx context.Context, opts claude.Options, in io.Reader, out io.Writer) error {
	done := make(chan struct{})
	defer close(done)
	lines := make(chan string)
	go func() {
		defer close(lines)
		sc := bufio.NewScanner(in)
		for sc.Scan() {
			select {
			case lines <- sc.Text():
			case <-done:
				return
			}
		}
	}()

	asks, withdrawn := make(chan *ask), make(chan *ask)
	opts.CanUseTool = func(ctx context.Context, req claude.PermissionRequest) (*claude.PermissionResult, error) {
		a := &ask{ctx: ctx, req: req, reply: make(chan *claude.PermissionResult, 1)}
		select {
		case asks <- a:
		case <-ctx.Done():
			return claude.Deny("cancelled"), nil
		case <-done:
			return claude.Deny("input closed"), nil
		}
		select {
		case res := <-a.reply:
			return res, nil
		case <-ctx.Done(): // e.g. after an interrupt
			select {
			case withdrawn <- a:
			case <-done:
			}
			return claude.Deny("cancelled"), nil
		}
	}

	q, err := claude.Start(ctx, opts)
	if err != nil {
		return err
	}
	defer q.Close()

	init, err := q.Initialized(ctx)
	if err != nil {
		return err
	}
	var info struct {
		Commands []struct{ Name string }  `json:"commands"`
		Models   []struct{ Value string } `json:"models"`
	}
	_ = json.Unmarshal(init, &info)
	fmt.Fprintf(out, "connected (pid %d): %d slash commands, %d models\n> ", q.PID(), len(info.Commands), len(info.Models))

	report := func(err error) {
		if err != nil {
			fmt.Fprintln(out, "error:", err)
		} else {
			fmt.Fprintln(out, "ok")
		}
	}

	busy := false
	var waiting []*ask // oldest first; the oldest is the one on screen
	for {
		select {
		case a := <-asks:
			waiting = append(waiting, a)
			if len(waiting) == 1 {
				showAsk(out, a.req)
			}

		case a := <-withdrawn:
			for i, w := range waiting {
				if w != a {
					continue
				}
				waiting = append(waiting[:i:i], waiting[i+1:]...)
				fmt.Fprintf(out, "\n(%s request cancelled)\n", a.req.ToolName)
				if i == 0 && len(waiting) > 0 {
					showAsk(out, waiting[0].req)
				}
				break
			}
			if len(waiting) == 0 && !busy {
				fmt.Fprint(out, "> ")
			}

		case line, ok := <-lines:
			if !ok {
				return nil
			}
			line = strings.TrimSpace(line)
			switch {
			case line == "/quit":
				return nil
			case line == "/stop":
				if _, err := q.Interrupt(ctx, false); err != nil {
					fmt.Fprintln(out, "interrupt:", err)
				}
			case len(waiting) > 0:
				a := waiting[0]
				waiting = waiting[1:]
				if a.ctx.Err() == nil {
					a.reply <- answer(a.req, line)
				}
				if len(waiting) > 0 {
					showAsk(out, waiting[0].req)
				}
			case line == "":
			case strings.HasPrefix(line, "/model "):
				report(q.SetModel(ctx, strings.TrimSpace(line[7:])))
			case strings.HasPrefix(line, "/mode "):
				report(q.SetPermissionMode(ctx, strings.TrimSpace(line[6:])))
			default:
				if err := q.SendText(line); err != nil {
					return err
				}
				busy = true
			}
			if !busy && len(waiting) == 0 {
				fmt.Fprint(out, "> ")
			}

		case m, ok := <-q.Messages():
			if !ok {
				return q.Err()
			}
			show(out, m)
			if m.Type == "result" {
				busy = false
				if len(waiting) == 0 {
					fmt.Fprint(out, "> ")
				}
			}
		}
	}
}

func showAsk(out io.Writer, req claude.PermissionRequest) {
	who := "Claude"
	if req.AgentID != "" {
		who = "Subagent " + req.AgentID
	}
	fmt.Fprintf(out, "\n%s wants to run %s\n  %s\n", who, req.ToolName, oneLine(req.Input))
	if req.NonBlocking {
		fmt.Fprintln(out, "  (Claude is not waiting for this answer)")
	}
	if req.AutoModeUnchecked {
		fmt.Fprintln(out, "  (auto mode could not check this action)")
	}
	fmt.Fprint(out, "Allow? [y/N/feedback] ")
}

func answer(req claude.PermissionRequest, line string) *claude.PermissionResult {
	switch strings.ToLower(line) {
	case "y", "yes":
		return claude.Allow(req.Input)
	case "", "n", "no":
		return claude.Deny("The user declined this action.")
	default:
		return claude.Deny(line) // feedback goes back to Claude
	}
}

func show(out io.Writer, m claude.Message) {
	switch m.Type {
	case "stream_event":
		var ev struct {
			Event struct {
				Delta struct {
					Type string `json:"type"`
					Text string `json:"text"`
				} `json:"delta"`
			} `json:"event"`
		}
		if json.Unmarshal(m.Raw, &ev) == nil && ev.Event.Delta.Type == "text_delta" && m.ParentToolUseID == "" {
			fmt.Fprint(out, ev.Event.Delta.Text)
		}
	case "assistant":
		var a struct {
			Message struct {
				Content []struct {
					Type  string          `json:"type"`
					Name  string          `json:"name"`
					Input json.RawMessage `json:"input"`
				} `json:"content"`
			} `json:"message"`
		}
		_ = json.Unmarshal(m.Raw, &a)
		for _, b := range a.Message.Content {
			if b.Type == "tool_use" {
				fmt.Fprintf(out, "\n%s\n", dim("["+b.Name+"] "+oneLine(b.Input)))
			}
		}
	case "result":
		var r struct {
			IsError        bool     `json:"is_error"`
			APIErrorStatus *int     `json:"api_error_status"`
			Result         string   `json:"result"`
			Errors         []string `json:"errors"`
			Cost           float64  `json:"total_cost_usd"`
			Turns          int      `json:"num_turns"`
		}
		_ = json.Unmarshal(m.Raw, &r)
		refused := m.UncheckedDenials()
		// Check is_error, not subtype: API errors arrive as subtype "success".
		// Refused unchecked actions also set is_error, on a finished reply.
		if r.IsError && (len(refused) == 0 || r.APIErrorStatus != nil || m.Subtype != "success") {
			text := r.Result
			if text == "" {
				text = strings.Join(r.Errors, "; ")
			}
			fmt.Fprintf(out, "\nerror (%s): %s\n", m.Subtype, text)
		} else {
			fmt.Fprintf(out, "\n%s\n", dim(fmt.Sprintf("(%d turns, $%.4f)", r.Turns, r.Cost)))
		}
		for _, d := range refused {
			in, _ := json.Marshal(d.ToolInput)
			fmt.Fprintf(out, "not run, auto mode could not check it: %s %s\n", d.ToolName, oneLine(in))
		}
	case "system", "user":
		// init, status, task_* and tool results: a real UI renders these.
	default:
		fmt.Fprintf(out, "\n%s\n", dim("(unhandled frame type "+m.Type+")")) // tolerant reader
	}
}

func oneLine(raw json.RawMessage) string {
	s := strings.Join(strings.Fields(string(raw)), " ")
	if len(s) > 200 {
		s = s[:200] + "…"
	}
	return s
}

func dim(s string) string { return "\x1b[2m" + s + "\x1b[0m" }
