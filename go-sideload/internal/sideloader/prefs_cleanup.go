package sideloader

import (
	"os"
	"path/filepath"
	"sort"
)

// stripDeveloperModeEncryptedHashRecursive 删除整棵 JSON 里任意深度的 developer_mode_encrypted_hash。
// macOS 上 Chrome 146+ 可能把该字段放在与 Windows 不同的嵌套路径下，仅删 extensions.ui 两处不够会导致仍走加密校验分支，开发者模式无法生效。
func stripDeveloperModeEncryptedHashRecursive(v interface{}) {
	switch m := v.(type) {
	case map[string]interface{}:
		delete(m, "developer_mode_encrypted_hash")
		for _, c := range m {
			stripDeveloperModeEncryptedHashRecursive(c)
		}
	case []interface{}:
		for _, c := range m {
			stripDeveloperModeEncryptedHashRecursive(c)
		}
	}
}

func profileHasPrefsFile(userDataDir, profile string) bool {
	p := filepath.Join(userDataDir, profile)
	if st, err := os.Stat(filepath.Join(p, "Preferences")); err == nil && !st.IsDir() {
		return true
	}
	if st, err := os.Stat(filepath.Join(p, "Secure Preferences")); err == nil && !st.IsDir() {
		return true
	}
	return false
}

// chromeProfileDirs 枚举 User Data 下真实存在 Preferences / Secure Preferences 的配置目录（含 Profile 2、Person 1 等），避免漏改配置文件。
func chromeProfileDirs(userDataDir string) []string {
	ents, err := os.ReadDir(userDataDir)
	if err != nil {
		return []string{"Default", "Profile 1", "Profile 2", "Profile 3"}
	}
	var names []string
	for _, e := range ents {
		if !e.IsDir() {
			continue
		}
		n := e.Name()
		if n == "System Profile" {
			continue
		}
		if profileHasPrefsFile(userDataDir, n) {
			names = append(names, n)
		}
	}
	if len(names) == 0 {
		return []string{"Default", "Profile 1", "Profile 2", "Profile 3"}
	}
	sort.Slice(names, func(i, j int) bool {
		if names[i] == "Default" {
			return true
		}
		if names[j] == "Default" {
			return false
		}
		return names[i] < names[j]
	})
	return names
}
