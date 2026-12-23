package claude

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"reflect"
	"strings"
	"testing"
	"time"
)

func TestProfileFor(t *testing.T) {
	for in, want := range map[string]string{
		"2.1.311": "2.1.311", "2.1.332": "2.1.311", "2.1.352": "2.1.311",
		"2.1.353": "2.1.353", "2.1.400": "2.1.353", "2.2.0": "2.1.353", "3.0.1": "2.1.353",
		"2.1.353 (Claude Code)\n": "2.1.353", "v2.1.311": "2.1.311",
	} {
		if p, err := ProfileFor(in); err != nil || p.CLIVersion != want {
			t.Errorf("ProfileFor(%q) = %s, %v; want %s", in, p.CLIVersion, err, want)
		}
	}
	for _, in := range []string{"2.1.310", "1.9.999", "", "latest", "2.1"} {
		if p, err := ProfileFor(in); err == nil {
			t.Errorf("ProfileFor(%q) = %s, want an error", in, p.CLIVersion)
		}
	}
	if d := DefaultProfile(); d.CLIVersion != TargetCLIVersion || d.SDKVersion != TargetSDKVersion {
		t.Errorf("DefaultProfile is %s / %s, the target constants say %s / %s", d.CLIVersion, d.SDKVersion, TargetCLIVersion, TargetSDKVersion)
	}
}

func TestCustomProfile(t *testing.T) {
	p := Profile2_1_353()
	p.CLIVersion, p.SDKVersion, p.McpServersDelivery = "2.1.360", "0.3.360", DeliverArgv
	l, err := resolveLaunch(&Options{Profile: p, McpServers: secretServer})
	if err != nil || l.profile != p || l.mcp {
		t.Errorf("custom profile not used: %+v, %v", l, err)
	}
	if _, err := resolveLaunch(&Options{Profile: Profile{UnsupportedErrorCode: true}}); err == nil {
		t.Error("a profile without versions must be refused, not replaced by the default")
	}
}

var secretServer = []McpServerConfig{{Name: "s", Config: json.RawMessage(`{"type":"stdio","command":"x","env":{"TOKEN":"hush"}}`)}}

// How MCP servers and settings reach the CLI, by profile and option.
func TestLaunchDelivery(t *testing.T) {
	const servers, inline = `{"s":{"type":"stdio","command":"x","env":{"TOKEN":"hush"}}}`, `{"env":{"K":"hush"}}`
	argvMcp := []string{"--mcp-config", `{"mcpServers":` + servers + `}`}
	argvSettings := []string{"--settings", inline}
	v311, v353 := Profile2_1_311(), Profile2_1_353()
	cases := []struct {
		name string
		o    Options
		argv []string
		init string // the end of the initialize request
	}{
		{"311 default", Options{Profile: v311, McpServers: secretServer, Settings: inline}, append(argvMcp[:2:2], argvSettings...), `"systemPrompt":[""]}`},
		{"353 default", Options{McpServers: secretServer, Settings: inline, AdditionalDirectories: []string{"/a"}, Plugins: []PluginConfig{{Path: "/p"}}},
			append([]string{"--add-dir=/a", "--await-initialize", "--plugin-dir=/p"}, argvSettings...), `"systemPrompt":[""],"mcpServers":` + servers + `}`},
		{"353 argv", Options{Profile: v353, McpServers: secretServer, McpServersDelivery: DeliverArgv}, argvMcp, `"systemPrompt":[""]}`},
		{"353 nothing to deliver", Options{SettingsDelivery: DeliverInitialize}, nil, `"systemPrompt":[""]}`},
		{"353 both", Options{McpServers: secretServer, Settings: " " + inline + "\n", SettingsDelivery: DeliverInitialize, NoSessionPersistence: true, ExtraArgs: []ExtraArg{Flag("x")}},
			[]string{"--await-initialize", "--no-session-persistence", "--initialize-fields=settings", "--x"}, `"systemPrompt":[""],"settings":` + inline + `,"mcpServers":` + servers + `}`},
		{"353 settings file", Options{Settings: "/etc/s.json", SettingsDelivery: DeliverInitialize}, []string{"--settings", "/etc/s.json"}, `"systemPrompt":[""]}`},
		{"353 sdk-url", Options{McpServers: secretServer, ExtraArgs: []ExtraArg{Arg("sdk-url", "u")}}, append(argvMcp[:2:2], "--sdk-url", "u"), `"systemPrompt":[""]}`},
		{"353 sdk-url wrapper", Options{McpServers: secretServer, ExecutableArgs: []string{"--sdk-url=u"}}, argvMcp, `"systemPrompt":[""]}`},
		{"353 ask", Options{AskWhenAutoModeCannotCheck: ptr(true), PerTaskStopAffordance: ptr(true), RapidFollowupPreempt: ptr(true)}, nil,
			`"systemPrompt":[""],"perTaskStopAffordance":true,"askWhenAutoModeCannotCheck":true,"rapidFollowupPreempt":true}`},
		{"311 ask", Options{Profile: v311, AskWhenAutoModeCannotCheck: ptr(true), PerTaskStopAffordance: ptr(true)}, nil, `"systemPrompt":[""],"perTaskStopAffordance":true}`},
	}
	for _, c := range cases {
		if rest := mustArgs(t, c.o)[5:]; !reflect.DeepEqual(rest, c.argv) && len(rest)+len(c.argv) > 0 {
			t.Errorf("%s: argv\n got  %q\n want %q", c.name, rest, c.argv)
		}
		l, err := resolveLaunch(&c.o)
		if err != nil {
			t.Fatal(err)
		}
		q := &Query{opts: c.o, launch: l}
		req, err := q.buildInitializeRequest(context.Background())
		if err != nil {
			t.Fatal(err)
		}
		if got, _ := marshalJSON(req); string(got) != `{"subtype":"initialize",`+c.init {
			t.Errorf("%s: initialize\n got  %s\n want …%s", c.name, got, c.init)
		}
	}
	for name, o := range map[string]Options{
		"mcp on 311":      {Profile: v311, McpServersDelivery: DeliverInitialize},
		"settings on 311": {Profile: v311, SettingsDelivery: DeliverInitialize},
		"unknown value":   {McpServersDelivery: "stdin"},
	} {
		if _, err := testArgs(o); err == nil {
			t.Errorf("%s: want an error", name)
		}
	}
}

// memTransport is a replayTransport whose CLI side the test drives.
type memTransport struct {
	*replayTransport
	ended chan struct{}
}

func newMem() *memTransport {
	return &memTransport{&replayTransport{lines: make(chan []byte, 16), exited: make(chan struct{})}, make(chan struct{})}
}
func (m *memTransport) EndInput() error { close(m.ended); return nil }
func (m *memTransport) frames() []string {
	m.mu.Lock()
	defer m.mu.Unlock()
	return append([]string(nil), m.written...)
}
func (m *memTransport) answerInitialize(extra string) {
	var f struct {
		RequestID string `json:"request_id"`
	}
	_ = json.Unmarshal([]byte(m.frames()[0]), &f)
	m.lines <- []byte(`{"type":"control_response","response":{"subtype":"success","request_id":"` + f.RequestID + `","response":{` + extra + `}}}`)
}

// Nothing may reach Claude before the CLI has confirmed launch values.
func TestLaunchValuesHoldPrompts(t *testing.T) {
	for _, c := range []struct {
		name  string
		o     Options
		reply string
		held  bool
		fails string
	}{
		{"no launch values", Options{}, ``, false, ""},
		{"argv", Options{McpServers: secretServer, McpServersDelivery: DeliverArgv}, ``, false, ""},
		{"mcp confirmed", Options{McpServers: secretServer}, `"mcp_servers_applied":true`, true, ""},
		{"mcp not loaded", Options{McpServers: secretServer}, `"mcp_servers_applied":false`, true, ""},
		{"mcp unknown to the CLI", Options{McpServers: secretServer}, `"claude_code_version":"2.1.320"`, true, "CLI 2.1.320 is too old"},
		{"settings confirmed", Options{Settings: "{}", SettingsDelivery: DeliverInitialize}, `"settings_applied":true`, true, ""},
		{"settings refused", Options{Settings: "{}", SettingsDelivery: DeliverInitialize}, `"settings_applied":false`, true, "did not confirm the settings"},
	} {
		t.Run(c.name, func(t *testing.T) {
			t.Parallel()
			tr := newMem()
			q, err := StartWithTransport(context.Background(), c.o, tr)
			if err != nil {
				t.Fatal(err)
			}
			defer q.Close()
			sent, asked := make(chan error, 1), make(chan error, 1)
			go func() { sent <- q.SendText("hi") }()
			go func() { _, err := q.Request(context.Background(), "set_model", F("model", "m")); asked <- err }()
			time.Sleep(100 * time.Millisecond)
			if n := len(tr.frames()); c.held != (n == 1) || n == 2 {
				t.Fatalf("%d frames written before the reply, held should be %v", n, c.held)
			}
			short, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
			defer cancel()
			if _, err := q.Request(short, "mcp_status"); err == nil {
				t.Error("a request must give up when its context ends")
			}
			tr.answerInitialize(c.reply)
			err = <-sent
			if c.fails == "" {
				if err != nil {
					t.Fatal(err)
				}
				return
			}
			if err == nil || !strings.Contains(err.Error(), c.fails) {
				t.Fatalf("Send: got %v, want %q", err, c.fails)
			}
			if err := <-asked; err == nil {
				t.Error("the held request must fail too")
			}
			if fr := tr.frames(); len(fr) != 1 {
				t.Errorf("frames written although launch values were not confirmed: %q", fr[1:])
			}
		})
	}
}

// Against a scripted process: the default delivery works, and a CLI too old for
// it gives an error that says what to do.
func TestMcpDeliveryProcess(t *testing.T) {
	opts, rec := fakeOptions(t, "basic")
	opts.McpServers = secretServer
	q, err := Start(context.Background(), opts)
	if err != nil {
		t.Fatal(err)
	}
	if err := q.SendText("hi"); err != nil {
		t.Fatal(err)
	}
	q.Close()
	if l := readRecord(t, rec); !strings.Contains(l[0], `"mcpServers":{"s":`) || !strings.HasPrefix(l[1], `{"type":"user"`) {
		t.Errorf("stdin: %q", l)
	}

	opts, _ = fakeOptions(t, "old-cli")
	opts.McpServers = secretServer
	if q, err = Start(context.Background(), opts); err != nil {
		t.Fatal(err)
	}
	defer q.Close()
	err = q.SendText("hi")
	var pe *ProcessError
	if !errors.As(err, &pe) || !strings.Contains(err.Error(), "code 1. This CLI is too old") || !strings.HasSuffix(err.Error(), "stderr: error: unknown option '--await-initialize'") {
		t.Errorf("got %v", err)
	}
}

// A resumed session may first run a tool call that a hook deferred. Its
// callbacks need stdin, so EndInput waits for that run.
func TestEndInputKeepsStdinForDeferredTool(t *testing.T) {
	hook := []HookEventConfig{{Event: "PreToolUse", Matchers: []HookMatcher{{Hooks: []HookFunc{
		func(context.Context, json.RawMessage, string) (any, error) { return nil, nil }}}}}}
	open := func(tr *memTransport) bool {
		select {
		case <-tr.ended:
			return false
		case <-time.After(100 * time.Millisecond):
			return true
		}
	}
	start := func(p Profile) (*Query, *memTransport) {
		tr := newMem()
		q, err := StartWithTransport(context.Background(), Options{Profile: p, Hooks: hook}, tr)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { q.Close() })
		_ = q.EndInput()
		return q, tr
	}
	if _, tr := start(Profile2_1_311()); open(tr) {
		t.Error("2.1.311: stdin must close at once")
	}
	_, tr := start(Profile2_1_353())
	if !open(tr) {
		t.Fatal("2.1.353: stdin closed before the initialize response")
	}
	tr.answerInitialize(``)
	if open(tr) {
		t.Error("2.1.353: no deferred tool, so stdin must close after the response")
	}
	_, tr = start(Profile2_1_353())
	tr.answerInitialize(`"resumes_deferred_tool":true`)
	if !open(tr) {
		t.Fatal("2.1.353: stdin closed before the deferred tool ran")
	}
	tr.lines <- []byte(`{"type":"result","subtype":"success","is_error":false,"result":"done"}`)
	if open(tr) {
		t.Error("2.1.353: stdin must close when the run ends")
	}
}

// Which later frames make the client forget an error result.
func TestErrorResultMemory(t *testing.T) {
	const failed = `{"type":"result","subtype":"success","is_error":true,"result":"boom"}`
	const modelLess = `{"type":"result","subtype":"success","is_error":false,"num_turns":0,"result":""}`
	for _, c := range []struct {
		name             string
		frames           []string
		kept311, kept353 bool
	}{
		{"nothing after", []string{failed}, true, true},
		{"assistant", []string{failed, `{"type":"assistant","parent_tool_use_id":null}`}, false, false},
		{"plugin_install", []string{failed, `{"type":"system","subtype":"plugin_install"}`}, false, true},
		{"session_writes_lost", []string{failed, `{"type":"system","subtype":"session_writes_lost"}`}, false, true},
		{"ui_ with op", []string{failed, `{"type":"system","subtype":"ui_x","op":"y"}`}, false, true},
		{"ui_ without op", []string{failed, `{"type":"system","subtype":"ui_x"}`}, false, false},
		{"model-less turn, then subagent", []string{failed, modelLess, `{"type":"assistant","parent_tool_use_id":"t"}`}, false, true},
		{"model-less turn, then rate limit", []string{failed, modelLess, `{"type":"rate_limit_event"}`}, false, true},
		{"model-less turn, then assistant", []string{failed, modelLess, `{"type":"assistant","parent_tool_use_id":null}`}, false, false},
	} {
		for _, p := range Profiles() {
			q := &Query{launch: launch{profile: p}, queue: newMessageQueue()}
			for _, f := range c.frames {
				var h frameHeader
				if err := json.Unmarshal([]byte(f), &h); err != nil {
					t.Fatal(err)
				}
				q.route(h, []byte(f))
			}
			last := q.lastError
			if q.modelLessEnded {
				last = q.beforeModelLess
			}
			want := c.kept353
			if p.CLIVersion == "2.1.311" {
				want = c.kept311
			}
			if (last.text == "boom") != want {
				t.Errorf("%s on %s: remembered %q, want kept=%v", c.name, p.CLIVersion, last.text, want)
			}
		}
	}
}

func TestReadLine(t *testing.T) {
	long := strings.Repeat("x", 300<<10) // longer than the read buffer
	for _, c := range []struct {
		name string
		in   string
		cfg  ProcessConfig
		want string
	}{
		{"last line without newline is kept", "a\r\n\nb", ProcessConfig{}, "a||b|EOF"},
		{"last line without newline is dropped", "a\nb", ProcessConfig{DropUnterminatedLine: true}, "a|EOF"},
		{"no limit", long + "\nb\n", ProcessConfig{}, long + "|b|EOF"},
		{"limit", "ok\n" + long + "\nb\n", ProcessConfig{MaxLineBytes: 1000}, "ok|too long|b|EOF"},
		{"limit is exact", "1234\n12345\n", ProcessConfig{MaxLineBytes: 4}, "1234|too long|EOF"},
	} {
		tr := NewProcessTransport(c.cfg).(*processTransport)
		tr.stdout = newStdoutReader(bytes.NewReader([]byte(c.in)))
		var got []string
		for len(got) < 10 {
			l, err := tr.ReadLine()
			var tooLong *LineTooLongError
			if errors.As(err, &tooLong) {
				got = append(got, "too long")
				continue
			}
			if err != nil {
				got = append(got, err.Error())
				break
			}
			got = append(got, string(l))
		}
		if g := strings.Join(got, "|"); g != c.want {
			t.Errorf("%s: got %.80q, want %.80q", c.name, g, c.want)
		}
	}
}

func TestHideExitCause(t *testing.T) {
	for hide, want := range map[bool]string{false: "a\ncli_exit_cause=x\nb", true: "a\n\nb"} {
		tr := NewProcessTransport(ProcessConfig{HideExitCause: hide}).(*processTransport)
		tr.stderrTail = []byte("a\ncli_exit_cause=x\nb\n")
		if got := tr.StderrTail(); got != want {
			t.Errorf("hide=%v: got %q, want %q", hide, got, want)
		}
	}
}

// integrationProfile returns the profile that fits a real binary.
func integrationProfile(t *testing.T, bin string) Profile {
	p, _ := integrationVersion(t, bin)
	return p
}

func integrationVersion(t *testing.T, bin string) (Profile, [3]int) {
	t.Helper()
	dir := t.TempDir()
	out, err := hermeticCommand(bin, dir, "--version").Output()
	if err != nil {
		t.Fatal(err)
	}
	p, err := ProfileFor(string(out))
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("CLI %s, profile %s", strings.TrimSpace(string(out)), p.CLIVersion)
	v, _ := parseVersion(string(out))
	return p, v
}

// TestIntegrationLaunchDelivery gives a real CLI an external MCP server and
// inline settings. Same opt-in variables as TestIntegrationRealCLI.
func TestIntegrationLaunchDelivery(t *testing.T) {
	bin, mock := os.Getenv("CLAUDE_INTEGRATION_BIN"), os.Getenv("CLAUDE_INTEGRATION_MOCK_URL")
	if bin == "" || mock == "" {
		t.Skip("set CLAUDE_INTEGRATION_BIN and CLAUDE_INTEGRATION_MOCK_URL to run")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	profile, version := integrationVersion(t, bin)
	server, _ := json.Marshal(map[string]any{"type": "stdio", "command": os.Args[0], "env": map[string]string{"CLAUDE_FAKE_SCENARIO": "mcp-server"}})
	options := func(p Profile) Options {
		dir := t.TempDir()
		return Options{
			Profile: p, PathToClaudeCodeExecutable: bin, Cwd: dir, Env: hermeticEnv(dir, mock),
			Model: "haiku", SettingSources: []string{}, NoSessionPersistence: true, InitializeTimeout: 60 * time.Second,
			McpServers: []McpServerConfig{{Name: "fake", Config: server}},
			Settings:   `{"permissions":{"deny":["Bash(delivered:*)"]}}`,
		}
	}
	check := func(t *testing.T, o Options, viaInitialize bool) {
		q, err := Start(ctx, o)
		if err != nil {
			t.Fatal(err)
		}
		defer q.Close()
		init, err := q.Initialized(ctx)
		if err != nil {
			t.Fatal(err)
		}
		if viaInitialize && string(initField(init, "mcp_servers_applied")) != "true" {
			t.Errorf("mcp_servers_applied: %s", initField(init, "mcp_servers_applied"))
		}
		var status json.RawMessage
		for !strings.Contains(string(status), `"connected"`) {
			if status, err = q.McpServerStatus(ctx); err != nil {
				t.Fatalf("%v; last status %s", err, status)
			}
			time.Sleep(50 * time.Millisecond)
		}
		if !strings.Contains(string(status), `"ping"`) {
			t.Errorf("the server's tool is missing: %s", status)
		}
		if s, err := q.GetSettings(ctx); err != nil || !strings.Contains(string(s), "delivered") {
			t.Errorf("settings not in effect: %v %s", err, s)
		}
	}
	t.Run("default", func(t *testing.T) { check(t, options(profile), profile.McpServersDelivery == DeliverInitialize) })
	if profile.InitializeDelivery {
		t.Run("settings in initialize", func(t *testing.T) {
			o := options(profile)
			o.SettingsDelivery = DeliverInitialize
			check(t, o, true)
		})
		return
	}
	if version[2] >= 326 { // 2.1.326-2.1.352: the newer profile works too
		t.Run("newer profile", func(t *testing.T) { check(t, options(Profile2_1_353()), true) })
		return
	}
	t.Run("newer profile fails clearly", func(t *testing.T) {
		q, err := Start(ctx, options(Profile2_1_353()))
		if err != nil {
			t.Fatal(err)
		}
		defer q.Close()
		if err := q.SendText("hi"); err == nil || !strings.Contains(err.Error(), "too old") {
			t.Errorf("got %v", err)
		} else {
			t.Log(err)
		}
	})
}
