package wire

import (
	"os"
	"path/filepath"
	"testing"
)

// eachCapture runs f on the transcripts of each supported CLI version's recorded
// runs, or on those under $CAPTURES when it is set.
func eachCapture(t *testing.T, f func(t *testing.T, files []string)) {
	roots := map[string]string{}
	if d := os.Getenv("CAPTURES"); d != "" {
		roots["CAPTURES"] = d
	} else {
		for _, v := range []string{BaseCLIVersion, CLIVersion} {
			roots[v] = filepath.Join("..", "..", "verification", "runs", "v"+v)
		}
	}
	for name, root := range roots {
		t.Run(name, func(t *testing.T) {
			files, _ := filepath.Glob(root + "/*/*/transcript.ndjson")
			more, _ := filepath.Glob(root + "/*/transcript.ndjson")
			if files = append(files, more...); len(files) == 0 {
				t.Skipf("no recordings under %s", root)
			}
			f(t, files)
		})
	}
}
