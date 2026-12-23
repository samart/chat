package claude

import (
	"encoding/json"

	"example.com/claudecli/wire"
)

// Wire returns the frame as a wire.Message union, which keeps Raw intact and
// offers typed As<Variant>() accessors.
func (m Message) Wire() (wire.Message, error) {
	var w wire.Message
	err := json.Unmarshal(m.Raw, &w)
	return w, err
}

// Decode returns the frame as its typed Go value, for example
// *wire.AssistantMessage, *wire.ResultSuccess or *wire.TaskStartedMessage.
// A frame type this package does not know yields an error; the frame's Raw
// JSON is still complete, so forward or log it rather than dropping it.
func (m Message) Decode() (any, error) {
	w, err := m.Wire()
	if err != nil {
		return nil, err
	}
	return w.Decode()
}

// UncheckedDenials returns the actions in a result frame that were refused
// because auto mode could not check them. From CLI 2.1.337 such a turn has
// is_error true, and the process later exits 1, although Claude finished its
// reply: show the reply and say which actions were refused. A result with
// api_error_status set is an API failure whatever this returns.
//
// It returns nil for every other frame.
func (m Message) UncheckedDenials() []wire.PermissionDenial {
	if m.Type != "result" {
		return nil
	}
	var r struct {
		PermissionDenials []wire.PermissionDenial `json:"permission_denials"`
	}
	if json.Unmarshal(m.Raw, &r) != nil {
		return nil
	}
	var out []wire.PermissionDenial
	for _, d := range r.PermissionDenials {
		if d.AutoModeUnchecked != "" {
			out = append(out, d)
		}
	}
	return out
}
