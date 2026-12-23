package claude

import (
	"errors"
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

// Profile is the set of wire behaviours that differ between the CLI versions
// this client supports. Everything not listed here is the same for all of them.
//
// Choose one with Options.Profile. The zero value means DefaultProfile. Two are
// built in, each copying the Agent SDK that ships with its CLI version:
//
//	claude.Options{}                                  // CLI 2.1.353
//	claude.Options{Profile: claude.Profile2_1_311()}  // CLI 2.1.311
//	p, err := claude.ProfileFor("2.1.332")            // the one to use for a binary
//
// A Profile is plain data, so a host can add its own: start from a built-in one
// and change fields. Set CLIVersion and SDKVersion too.
type Profile struct {
	// CLIVersion and SDKVersion name the pair the profile copies. SDKVersion is
	// sent as CLAUDE_AGENT_SDK_VERSION unless Options.SDKVersion is set.
	CLIVersion string
	SDKVersion string

	// McpServersDelivery is used when Options.McpServersDelivery is empty.
	McpServersDelivery Delivery
	// InitializeDelivery: the CLI can read launch values from the initialize
	// request (--await-initialize). DeliverInitialize needs it.
	InitializeDelivery bool

	// AskWhenAutoModeCannotCheck: initialize can carry askWhenAutoModeCannotCheck.
	AskWhenAutoModeCannotCheck bool
	// UnsupportedErrorCode: the reply to an unknown request subtype carries
	// error_code "unsupported_request".
	UnsupportedErrorCode bool
	// ResumesDeferredTool: EndInput with no message sent keeps stdin open when
	// the initialize response says a deferred tool call will run.
	ResumesDeferredTool bool
	// NarrowErrorReset: fewer frames clear the remembered error result, so it
	// more often replaces the bare exit error. See onOtherFrame.
	NarrowErrorReset bool

	// DisableBunCrashReporting sets BUN_ENABLE_CRASH_REPORTING=0 for the CLI
	// unless the environment configures crash reports.
	DisableBunCrashReporting bool
	// DropUnterminatedLine: a last stdout line with no newline is ignored
	// (the CLI died while writing it).
	DropUnterminatedLine bool
	// MaxLineBytes is used when Options.MaxLineBytes is 0. 0 means no limit.
	MaxLineBytes int
	// HideExitCause removes the CLI's "cli_exit_cause=" lines from error text.
	HideExitCause bool
}

// Delivery is how a launch value reaches the CLI.
type Delivery string

const (
	// DeliverArgv puts the value on the command line. Every CLI version reads
	// it, but other users of the machine can read it too.
	DeliverArgv Delivery = "argv"
	// DeliverInitialize sends the value over stdin in the initialize request.
	// Prompts and control requests then wait until the CLI has confirmed it.
	DeliverInitialize Delivery = "initialize"
)

// Profile2_1_353 copies Agent SDK 0.3.353 for CLI 2.1.353
// (research/parity/transport-0.3.353.md).
func Profile2_1_353() Profile {
	return Profile{
		CLIVersion:                 "2.1.353",
		SDKVersion:                 "0.3.353",
		McpServersDelivery:         DeliverInitialize,
		InitializeDelivery:         true,
		AskWhenAutoModeCannotCheck: true,
		UnsupportedErrorCode:       true,
		ResumesDeferredTool:        true,
		NarrowErrorReset:           true,
		DisableBunCrashReporting:   true,
		DropUnterminatedLine:       true,
		MaxLineBytes:               500 << 20,
		HideExitCause:              true,
	}
}

// Profile2_1_311 copies Agent SDK 0.3.311 for CLI 2.1.311
// (research/parity/transport-0.3.311.md).
func Profile2_1_311() Profile {
	return Profile{
		CLIVersion:         "2.1.311",
		SDKVersion:         "0.3.311",
		McpServersDelivery: DeliverArgv,
	}
}

// DefaultProfile is the baseline: the profile for TargetCLIVersion.
func DefaultProfile() Profile { return Profile2_1_353() }

// Profiles returns the built-in profiles, newest first.
func Profiles() []Profile { return []Profile{Profile2_1_353(), Profile2_1_311()} }

var cliVersionPattern = regexp.MustCompile(`^\s*v?(\d+)\.(\d+)\.(\d+)`)

func parseVersion(s string) (v [3]int, ok bool) {
	m := cliVersionPattern.FindStringSubmatch(s)
	if m == nil {
		return v, false
	}
	for i := range v {
		n, err := strconv.Atoi(m[i+1])
		if err != nil {
			return v, false
		}
		v[i] = n
	}
	return v, true
}

// ProfileFor returns the newest built-in profile that is not newer than
// cliVersion. It accepts "2.1.332" or the output of `claude --version`. A CLI
// between two profiles gets the older one, whose behaviour it still accepts;
// one newer than every profile gets the newest. A CLI older than every profile
// is an error.
func ProfileFor(cliVersion string) (Profile, error) {
	want, ok := parseVersion(cliVersion)
	if !ok {
		return Profile{}, fmt.Errorf("claude: %q is not a CLI version", cliVersion)
	}
	all := Profiles()
	for _, p := range all {
		have, _ := parseVersion(p.CLIVersion)
		older := false
		for i := range want {
			if want[i] != have[i] {
				older = want[i] < have[i]
				break
			}
		}
		if !older {
			return p, nil
		}
	}
	return Profile{}, fmt.Errorf("claude: CLI %s is older than the oldest supported version, %s", strings.TrimSpace(cliVersion), all[len(all)-1].CLIVersion)
}

// launch is Options with the profile and the deliveries settled.
type launch struct {
	profile  Profile
	mcp      bool   // external MCP servers travel in initialize
	settings string // inline settings object that travels in initialize
}

func (l launch) viaInitialize() bool { return l.mcp || l.settings != "" }

func resolveLaunch(o *Options) (launch, error) {
	l := launch{profile: o.Profile}
	if l.profile == (Profile{}) {
		l.profile = DefaultProfile()
	}
	p := l.profile
	if p.CLIVersion == "" || p.SDKVersion == "" {
		return l, errors.New("claude: Options.Profile needs CLIVersion and SDKVersion; start from a built-in profile")
	}
	mcp := o.McpServersDelivery
	if mcp == "" {
		mcp = p.McpServersDelivery
	}
	for _, d := range []struct {
		name  string
		value Delivery
	}{{"McpServersDelivery", mcp}, {"SettingsDelivery", o.SettingsDelivery}} {
		switch d.value {
		case "", DeliverArgv:
		case DeliverInitialize:
			if !p.InitializeDelivery {
				return l, fmt.Errorf("claude: %s %q is not available for CLI %s; use %q", d.name, d.value, p.CLIVersion, DeliverArgv)
			}
		default:
			return l, fmt.Errorf("claude: invalid %s %q: expected %q or %q", d.name, d.value, DeliverArgv, DeliverInitialize)
		}
	}
	// A session started with --sdk-url cannot read initialize at launch.
	if !usesSDKURL(o) {
		l.mcp = mcp == DeliverInitialize && len(o.McpServers) > 0
		if o.SettingsDelivery == DeliverInitialize {
			l.settings = inlineSettings(o.Settings)
		}
	}
	return l, nil
}

func usesSDKURL(o *Options) bool {
	for _, a := range o.ExtraArgs {
		if a.Key == "sdk-url" || strings.HasPrefix(a.Key, "sdk-url=") {
			return true
		}
	}
	for _, a := range o.ExecutableArgs {
		if a == "--sdk-url" || strings.HasPrefix(a, "--sdk-url=") {
			return true
		}
	}
	return false
}
