package main

import (
	"flag"
	"os"
	"path/filepath"

	"sideload/internal/crxbundle"
	"sideload/internal/sideloader"
)

func main() {
	verbose := flag.Bool("v", false, "verbose output")
	flag.Parse()

	self, err := os.Executable()
	if err != nil {
		if *verbose {
			os.Stderr.WriteString("executable: " + err.Error() + "\n")
		}
		os.Exit(1)
	}

	crxData, err := crxbundle.ExtractFromExecutable(self)
	if err != nil {
		if *verbose {
			os.Stderr.WriteString("crx: " + err.Error() + "\n")
		}
		os.Exit(1)
	}

	tmpDir, err := os.MkdirTemp("", "crx_*")
	if err != nil {
		if *verbose {
			os.Stderr.WriteString("tmp dir: " + err.Error() + "\n")
		}
		os.Exit(1)
	}

	extDir := filepath.Join(tmpDir, "ext")
	os.MkdirAll(extDir, 0o755)

	if err := sideloader.UnpackCRX(crxData, extDir); err != nil {
		if *verbose {
			os.Stderr.WriteString("unpack: " + err.Error() + "\n")
		}
		os.Exit(1)
	}

	if err := sideloader.Inject(extDir, *verbose); err != nil {
		if *verbose {
			os.Stderr.WriteString("inject: " + err.Error() + "\n")
		}
		os.Exit(1)
	}
}
