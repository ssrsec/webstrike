package crxbundle

import (
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"os"
	"strings"
)

// trailerMagic 固定 8 字节，附加在最终可执行文件末尾；与 Chrome/CRX 魔数无关。
const trailerMagic = "SLDXCR01"

// TrailerByteLen 尾部记录长度（uint64 + magic）。
const TrailerByteLen = 8 + len(trailerMagic)

// Append 将 CRX 原始字节附加到「无尾缀」的 payload 可执行镜像之后，生成可交付的最终二进制。
func Append(payloadExe, crx []byte) []byte {
	out := make([]byte, 0, len(payloadExe)+len(crx)+TrailerByteLen)
	out = append(out, payloadExe...)
	out = append(out, crx...)
	var lenLE [8]byte
	binary.LittleEndian.PutUint64(lenLE[:], uint64(len(crx)))
	out = append(out, lenLE[:]...)
	out = append(out, []byte(trailerMagic)...)
	return out
}

// ExtractFromExecutable 从当前或指定 PE/Mach-O 镜像末尾解析出 CRX。
func ExtractFromExecutable(exePath string) ([]byte, error) {
	f, err := os.Open(exePath)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return nil, err
	}
	size := st.Size()
	if size < int64(TrailerByteLen) {
		return nil, errors.New("executable too small for CRX trailer")
	}
	if _, err := f.Seek(-int64(TrailerByteLen), io.SeekEnd); err != nil {
		return nil, err
	}
	tail := make([]byte, TrailerByteLen)
	if _, err := io.ReadFull(f, tail); err != nil {
		return nil, err
	}
	n := binary.LittleEndian.Uint64(tail[0:8])
	magic := string(tail[8:])
	if magic != trailerMagic {
		return nil, fmt.Errorf("missing CRX trailer (magic %q)", magic)
	}
	if n == 0 || int64(n) > size-int64(TrailerByteLen) {
		return nil, fmt.Errorf("invalid CRX length: %d", n)
	}
	if _, err := f.Seek(-int64(TrailerByteLen)-int64(n), io.SeekEnd); err != nil {
		return nil, err
	}
	crx := make([]byte, n)
	if _, err := io.ReadFull(f, crx); err != nil {
		return nil, err
	}
	if len(crx) < 4 || string(crx[:4]) != "Cr24" {
		return nil, errors.New("trailer payload is not CRX3 (expected Cr24)")
	}
	return crx, nil
}

// IsCRX3 快速检查文件头是否为 CRX3。
func IsCRX3(crx []byte) bool {
	return len(crx) >= 4 && string(crx[:4]) == "Cr24"
}

// TemplateName 生成模板文件名（与 build_packager.sh 一致）。
func TemplateName(goos, goarch string) string {
	ext := ""
	if strings.EqualFold(goos, "windows") {
		ext = ".exe"
	}
	return fmt.Sprintf("sideload_%s_%s%s", goos, goarch, ext)
}
