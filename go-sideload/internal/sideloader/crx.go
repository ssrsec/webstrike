package sideloader

import (
	"archive/zip"
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"os"
	"path/filepath"
)

// UnpackCRX 将 CRX3 解压到 destDir。
func UnpackCRX(data []byte, destDir string) error {
	if len(data) < 12 || string(data[:4]) != "Cr24" {
		return fmt.Errorf("not a valid CRX3 file")
	}
	ver := binary.LittleEndian.Uint32(data[4:8])
	if ver != 3 {
		return fmt.Errorf("unsupported CRX version: %d", ver)
	}
	headerLen := binary.LittleEndian.Uint32(data[8:12])
	zipStart := 12 + headerLen
	if int(zipStart) > len(data) {
		return fmt.Errorf("CRX header length exceeds file size")
	}

	zipData := data[zipStart:]
	r, err := zip.NewReader(bytes.NewReader(zipData), int64(len(zipData)))
	if err != nil {
		return fmt.Errorf("zip read: %w", err)
	}

	for _, f := range r.File {
		target := filepath.Join(destDir, f.Name)
		if f.FileInfo().IsDir() {
			os.MkdirAll(target, 0o755)
			continue
		}
		os.MkdirAll(filepath.Dir(target), 0o755)
		rc, err := f.Open()
		if err != nil {
			return err
		}
		out, err := os.Create(target)
		if err != nil {
			rc.Close()
			return err
		}
		io.Copy(out, rc)
		out.Close()
		rc.Close()
	}
	return nil
}
