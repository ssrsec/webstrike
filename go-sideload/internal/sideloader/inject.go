package sideloader

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

var chromeSeed = []byte{
	0xe7, 0x48, 0xf3, 0x36, 0xd8, 0x5e, 0xa5, 0xf9,
	0xdc, 0xdf, 0x25, 0xd8, 0xf3, 0x47, 0xa6, 0x5b,
	0x4c, 0xdf, 0x66, 0x76, 0x00, 0xf0, 0x2d, 0xf6,
	0x72, 0x4a, 0x2a, 0xf1, 0x8a, 0x21, 0x2d, 0x26,
	0xb7, 0x88, 0xa2, 0x50, 0x86, 0x91, 0x0c, 0xf3,
	0xa9, 0x03, 0x13, 0x69, 0x68, 0x71, 0xf3, 0xdc,
	0x05, 0x82, 0x37, 0x30, 0xc9, 0x1d, 0xf8, 0xba,
	0x5c, 0x4f, 0xd9, 0xc8, 0x84, 0xb5, 0x05, 0xa8,
}

func computeExtID(absPath string) string {
	h := sha256.Sum256(extIDBytes(absPath))
	hexStr := hex.EncodeToString(h[:])
	alphabet := "abcdefghijklmnop"
	var sb strings.Builder
	for i := 0; i < 32 && i < len(hexStr); i++ {
		var v int
		fmt.Sscanf(string(hexStr[i]), "%x", &v)
		sb.WriteByte(alphabet[v])
	}
	return sb.String()
}

func computeHMAC(deviceID, path, jsonValue string) string {
	mac := hmac.New(sha256.New, chromeSeed)
	mac.Write([]byte(deviceID + path + jsonValue))
	return strings.ToUpper(hex.EncodeToString(mac.Sum(nil)))
}

func computeSuperMAC(fileContent []byte, deviceID string) (string, error) {
	var raw map[string]json.RawMessage
	if err := json.Unmarshal(fileContent, &raw); err != nil {
		return "", err
	}
	protRaw, ok := raw["protection"]
	if !ok {
		return "", fmt.Errorf("no protection key")
	}
	var prot map[string]json.RawMessage
	if err := json.Unmarshal(protRaw, &prot); err != nil {
		return "", err
	}
	macsRaw, ok := prot["macs"]
	if !ok {
		return "", fmt.Errorf("no protection.macs key")
	}
	macsJSON := compactJSON(macsRaw)
	mac := hmac.New(sha256.New, chromeSeed)
	mac.Write([]byte(deviceID + macsJSON))
	return strings.ToUpper(hex.EncodeToString(mac.Sum(nil))), nil
}

func compactJSON(data json.RawMessage) string {
	var buf strings.Builder
	for _, b := range data {
		if b != ' ' && b != '\n' && b != '\r' && b != '\t' {
			buf.WriteByte(b)
		}
	}
	return buf.String()
}

func removeEmpty(v interface{}) interface{} {
	switch val := v.(type) {
	case map[string]interface{}:
		for k, child := range val {
			child = removeEmpty(child)
			val[k] = child
			if isEmpty(child) {
				delete(val, k)
			}
		}
		return val
	case []interface{}:
		result := make([]interface{}, 0, len(val))
		for _, child := range val {
			child = removeEmpty(child)
			if !isEmpty(child) {
				result = append(result, child)
			}
		}
		return result
	}
	return v
}

func isEmpty(v interface{}) bool {
	switch val := v.(type) {
	case map[string]interface{}:
		return len(val) == 0
	case []interface{}:
		return len(val) == 0
	case string:
		return val == ""
	case nil:
		return true
	case bool:
		return false
	case float64:
		return false
	}
	return false
}

func marshalForHMAC(v interface{}) string {
	if m, ok := v.(map[string]interface{}); ok {
		removeEmpty(m)
	}
	var buf strings.Builder
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	enc.Encode(v)
	s := strings.TrimRight(buf.String(), "\n")
	s = strings.ReplaceAll(s, "<", "\\u003C")
	s = strings.ReplaceAll(s, "\\u2122", "\u2122")
	return s
}

// Inject 将已解压的扩展目录写入 Chrome 偏好（与 Python sideload --inject 等价）。
func Inject(extDir string, verbose bool) error {
	absPath, err := filepath.Abs(extDir)
	if err != nil {
		return err
	}

	manifestPath := filepath.Join(absPath, "manifest.json")
	manifestData, err := os.ReadFile(manifestPath)
	if err != nil {
		return fmt.Errorf("manifest.json not found in %s", absPath)
	}

	var manifest map[string]interface{}
	json.Unmarshal(manifestData, &manifest)
	version := "1.0.0"
	if v, ok := manifest["version"].(string); ok {
		version = v
	}

	killChrome()

	extID := computeExtID(absPath)
	deviceID, err := getDeviceID()
	if err != nil {
		return err
	}

	if verbose {
		fmt.Printf("[*] Extension:  %s\n", absPath)
		fmt.Printf("[*] ID:         %s\n", extID)
		fmt.Printf("[*] Version:    %s\n", version)
		fmt.Printf("[*] Device ID:  %s\n", deviceID)
	}

	installTime := fmt.Sprintf("%d", time.Now().UnixMicro()+11644473600000000)

	permissions := toStringSlice(manifest["permissions"])
	hostPerms := toStringSlice(manifest["host_permissions"])
	if len(hostPerms) == 0 {
		hostPerms = []interface{}{"<all_urls>"}
	}

	extSettings := map[string]interface{}{
		"active_permissions": map[string]interface{}{
			"api":                  permissions,
			"explicit_host":        hostPerms,
			"manifest_permissions": []interface{}{},
			"scriptable_host":      []interface{}{},
		},
		"commands":                   map[string]interface{}{},
		"content_settings":           []interface{}{},
		"creation_flags":             float64(38),
		"first_install_time":         installTime,
		"from_webstore":              false,
		"granted_permissions": map[string]interface{}{
			"api":                  permissions,
			"explicit_host":        hostPerms,
			"manifest_permissions": []interface{}{},
			"scriptable_host":      []interface{}{},
		},
		"incognito_content_settings": []interface{}{},
		"incognito_preferences":      map[string]interface{}{},
		"last_update_time":           installTime,
		"location":                   float64(4),
		"newAllowFileAccess":         true,
		"path":                       absPath,
		"preferences":                map[string]interface{}{},
		"regular_only_preferences":   map[string]interface{}{},
		"state":                      float64(1),
		"was_installed_by_default":   false,
		"was_installed_by_oem":       false,
		"withholding_permissions":    false,
	}
	if runtime.GOOS == "darwin" {
		// 未开开发者模式时 Chrome 常为未打包扩展设置 disable_reasons；清零并标记 acknowledged，避免仅「装上」但不启用。
		extSettings["disable_reasons"] = float64(0)
		extSettings["acknowledged"] = true
	}

	userDataDir := getUserDataDir()
	modified := 0
	profiles := chromeProfileDirs(userDataDir)
	fileNames := []string{"Secure Preferences", "Preferences"}

	for _, profile := range profiles {
		for _, fname := range fileNames {
			fpath := filepath.Join(userDataDir, profile, fname)
			if _, err := os.Stat(fpath); err != nil {
				continue
			}
			ok, err := patchPrefsFile(fpath, extID, deviceID, extSettings, verbose)
			if err != nil && verbose {
				fmt.Printf("  [!] %s/%s: %v\n", profile, fname, err)
			}
			if ok {
				modified++
			}
		}
	}

	if modified == 0 {
		return fmt.Errorf("no Chrome profile found")
	}

	if verbose {
		fmt.Printf("[+] Injected into %d preference file(s)\n", modified)
	}
	launchChrome()
	return nil
}

func patchPrefsFile(fpath, extID, deviceID string, extSettings map[string]interface{}, verbose bool) (bool, error) {
	raw, err := os.ReadFile(fpath)
	if err != nil {
		return false, err
	}

	var data map[string]interface{}
	if err := json.Unmarshal(raw, &data); err != nil {
		return false, err
	}

	stripDeveloperModeEncryptedHashRecursive(data)

	ensureMap(data, "extensions")
	extensions := data["extensions"].(map[string]interface{})
	ensureMap(extensions, "ui")
	extensions["ui"].(map[string]interface{})["developer_mode"] = true
	ensureMap(data, "profile")
	data["profile"].(map[string]interface{})["exit_type"] = "Normal"
	ensureMap(extensions, "settings")
	extensions["settings"].(map[string]interface{})[extID] = extSettings

	ensureMap(data, "protection")
	prot := data["protection"].(map[string]interface{})
	ensureMap(prot, "macs")
	macs := prot["macs"].(map[string]interface{})
	ensureMap(macs, "extensions")
	extMacs := macs["extensions"].(map[string]interface{})
	ensureMap(extMacs, "settings")
	ensureMap(extMacs, "ui")

	extMAC := computeHMAC(deviceID, "extensions.settings."+extID, marshalForHMAC(extSettings))
	extMacs["settings"].(map[string]interface{})[extID] = extMAC

	devMAC := computeHMAC(deviceID, "extensions.ui.developer_mode", "true")
	extMacs["ui"].(map[string]interface{})["developer_mode"] = devMAC
	delete(extMacs["ui"].(map[string]interface{}), "developer_mode_encrypted_hash")

	// Preferences Account Storage：Chromium 为可同步 pref 注册 account_values.<原路径> 镜像（见 chrome_pref_service_factory GetTrackingConfiguration）。
	// 仅删 account_values 里的 developer_mode 会导致双写层合并后仍视为未开启开发者模式；须写入 true 并为 account_values.extensions.ui.developer_mode 单独计算 HMAC。
	ensureMap(data, "account_values")
	avRoot := data["account_values"].(map[string]interface{})
	ensureMap(avRoot, "extensions")
	ensureMap(avRoot["extensions"].(map[string]interface{}), "ui")
	avRootUI := avRoot["extensions"].(map[string]interface{})["ui"].(map[string]interface{})
	avRootUI["developer_mode"] = true
	delete(avRootUI, "developer_mode_encrypted_hash")

	ensureMap(macs, "account_values")
	avMacs := macs["account_values"].(map[string]interface{})
	ensureMap(avMacs, "extensions")
	ensureMap(avMacs["extensions"].(map[string]interface{}), "ui")
	avMacsUI := avMacs["extensions"].(map[string]interface{})["ui"].(map[string]interface{})
	accDevMAC := computeHMAC(deviceID, "account_values.extensions.ui.developer_mode", "true")
	avMacsUI["developer_mode"] = accDevMAC
	delete(avMacsUI, "developer_mode_encrypted_hash")

	out, _ := json.Marshal(data)
	if err := os.WriteFile(fpath, out, 0o644); err != nil {
		return false, err
	}

	fileContent, _ := os.ReadFile(fpath)
	superMAC, err := computeSuperMAC(fileContent, deviceID)
	if err == nil {
		prot["super_mac"] = superMAC
		out, _ = json.Marshal(data)
		os.WriteFile(fpath, out, 0o644)
	}

	if verbose {
		fname := filepath.Base(fpath)
		fmt.Printf("  [+] %s: ext=%s... dev=%s... acc_dev=%s...\n", fname, extMAC[:12], devMAC[:12], accDevMAC[:12])
	}
	return true, nil
}

func ensureMap(parent map[string]interface{}, key string) {
	if _, ok := parent[key]; !ok {
		parent[key] = map[string]interface{}{}
	} else if _, ok := parent[key].(map[string]interface{}); !ok {
		parent[key] = map[string]interface{}{}
	}
}

func toStringSlice(v interface{}) []interface{} {
	if arr, ok := v.([]interface{}); ok {
		return arr
	}
	return []interface{}{}
}
