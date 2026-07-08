//go:build darwin

package sideloader

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

// getDeviceID 必须与 Chromium GetDeterministicMachineSpecificId(mac) 一致：
// services/preferences/tracked/device_id_mac.cc 使用 IOPlatformExpertDevice 的 IOPlatformUUID。
// 旧实现误用 en0 MAC，会导致 HMAC 与 Chrome 不一致，偏好被丢弃、扩展装不上。
func getDeviceID() (string, error) {
	out, err := exec.Command("/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice").Output()
	if err == nil {
		re := regexp.MustCompile(`"IOPlatformUUID"\s*=\s*"([^"]+)"`)
		m := re.FindSubmatch(out)
		if len(m) >= 2 {
			return string(m[1]), nil
		}
	}
	out2, err2 := exec.Command("/usr/sbin/sysctl", "-n", "hw.uuid").Output()
	if err2 == nil {
		u := strings.TrimSpace(string(out2))
		if u != "" {
			return u, nil
		}
	}
	return "", fmt.Errorf("cannot read IOPlatformUUID (ioreg/sysctl); macOS device id required for Chrome HMAC")
}

func extIDBytes(absPath string) []byte {
	return []byte(absPath)
}

func getUserDataDir() string {
	home, _ := os.UserHomeDir()
	return filepath.Join(home, "Library", "Application Support", "Google", "Chrome")
}

func killChrome() {
	out, _ := exec.Command("pgrep", "-x", "Google Chrome").Output()
	if len(strings.TrimSpace(string(out))) > 0 {
		exec.Command("pkill", "-9", "Google Chrome").Run()
		time.Sleep(2 * time.Second)
	}
}

func launchChrome() {
	p := "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
	if _, err := os.Stat(p); err == nil {
		exec.Command("open", "-a", "Google Chrome").Start()
	}
}
