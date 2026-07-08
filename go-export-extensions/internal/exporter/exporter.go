package exporter

import (
	"archive/zip"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"unicode"
)

// 与 Python 版一致：不导出内置/内部等来源；state==0 视为禁用。
var skipLocations = map[int64]struct{}{5: {}, 10: {}}

var locNames = map[int64]string{
	1:  "商店安装",
	4:  "未打包",
	5:  "内置组件",
	10: "内部",
}

// ExtInfo 单个扩展在 Preferences 中的摘要。
type ExtInfo struct {
	ID       string
	Name     string
	Version  string
	Location *int64
	State    *int64
	Path     string
	Profile  string
}

func intFromJSON(v interface{}) (int64, bool) {
	switch x := v.(type) {
	case float64:
		return int64(x), true
	case int64:
		return x, true
	case int:
		return int64(x), true
	case json.Number:
		i, err := x.Int64()
		return i, err == nil
	default:
		return 0, false
	}
}

func stringFromJSON(v interface{}) string {
	if s, ok := v.(string); ok {
		return s
	}
	return ""
}

// ListChromeProfiles 扫描 User Data 下含 Preferences 的目录（比硬编码 Default/Profile N 更兼容）。
func ListChromeProfiles(userData string) ([]string, error) {
	entries, err := os.ReadDir(userData)
	if err != nil {
		return nil, err
	}
	var names []string
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		name := e.Name()
		if name == "System Profile" {
			continue
		}
		dir := filepath.Join(userData, name)
		if fileExists(filepath.Join(dir, "Preferences")) || fileExists(filepath.Join(dir, "Secure Preferences")) {
			names = append(names, name)
		}
	}
	sort.Slice(names, func(i, j int) bool {
		a, b := names[i], names[j]
		if a == "Default" {
			return true
		}
		if b == "Default" {
			return false
		}
		return a < b
	})
	return names, nil
}

func fileExists(p string) bool {
	st, err := os.Stat(p)
	return err == nil && !st.IsDir()
}

// LoadInstalledExtensions 合并各 Profile 的 extensions.settings（同 ID 保留先扫描到的条目）。
func LoadInstalledExtensions(userData string) (map[string]ExtInfo, error) {
	profiles, err := ListChromeProfiles(userData)
	if err != nil {
		return nil, err
	}
	out := make(map[string]ExtInfo)
	for _, profile := range profiles {
		for _, fname := range []string{"Secure Preferences", "Preferences"} {
			fpath := filepath.Join(userData, profile, fname)
			raw, err := os.ReadFile(fpath)
			if err != nil {
				continue
			}
			var root map[string]interface{}
			if json.Unmarshal(raw, &root) != nil {
				continue
			}
			extRoot, ok := root["extensions"].(map[string]interface{})
			if !ok {
				continue
			}
			settings, ok := extRoot["settings"].(map[string]interface{})
			if !ok {
				continue
			}
			for extID, rawEntry := range settings {
				if _, dup := out[extID]; dup {
					continue
				}
				entry, ok := rawEntry.(map[string]interface{})
				if !ok {
					continue
				}
				info := ExtInfo{ID: extID, Profile: profile}
				if m, ok := entry["manifest"].(map[string]interface{}); ok {
					info.Name = stringFromJSON(m["name"])
					if info.Name == "" {
						info.Name = extID
					}
					info.Version = stringFromJSON(m["version"])
					if info.Version == "" {
						info.Version = "?"
					}
				} else {
					info.Name = extID
					info.Version = "?"
				}
				info.Path = stringFromJSON(entry["path"])
				if loc, ok := intFromJSON(entry["location"]); ok {
					info.Location = new(int64)
					*info.Location = loc
				}
				if st, ok := intFromJSON(entry["state"]); ok {
					info.State = new(int64)
					*info.State = st
				}
				out[extID] = info
			}
		}
	}
	return out, nil
}

// ResolveExtensionPath 解析扩展源码目录（未打包路径、或 Extensions/<id>/<version>）。
func ResolveExtensionPath(userData string, info ExtInfo) string {
	raw := strings.TrimSpace(info.Path)
	if raw == "" {
		return ""
	}
	if filepath.IsAbs(raw) {
		if st, err := os.Stat(raw); err == nil && st.IsDir() {
			return raw
		}
		return ""
	}
	profile := info.Profile
	if profile == "" {
		profile = "Default"
	}
	candidate := filepath.Join(userData, profile, "Extensions", raw)
	if st, err := os.Stat(candidate); err == nil && st.IsDir() {
		return candidate
	}
	extDir := filepath.Join(userData, profile, "Extensions", info.ID)
	ents, err := os.ReadDir(extDir)
	if err != nil {
		return ""
	}
	var vers []string
	for _, e := range ents {
		if !e.IsDir() {
			continue
		}
		vpath := filepath.Join(extDir, e.Name())
		if fileExists(filepath.Join(vpath, "manifest.json")) {
			vers = append(vers, e.Name())
		}
	}
	if len(vers) == 0 {
		return ""
	}
	sort.Slice(vers, func(i, j int) bool { return vers[i] > vers[j] })
	return filepath.Join(extDir, vers[0])
}

func shouldSkipExport(info ExtInfo) bool {
	if info.Location != nil {
		if _, skip := skipLocations[*info.Location]; skip {
			return true
		}
	} else {
		return true
	}
	if info.State != nil && *info.State == 0 {
		return true
	}
	return false
}

func safeZipBaseName(name, extID string) string {
	var b strings.Builder
	for _, r := range name {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '.' || r == '_' || r == '-' || unicode.IsSpace(r) {
			b.WriteRune(r)
		}
	}
	s := strings.TrimSpace(b.String())
	if s == "" {
		return extID
	}
	shortID := extID
	if len(shortID) > 8 {
		shortID = shortID[:8]
	}
	return fmt.Sprintf("%s_%s.zip", s, shortID)
}

// ExportExtension 将扩展目录打包为 ZIP，排除 _metadata（与 Python 一致）。
func ExportExtension(extDir string, info ExtInfo, outputDir string) (zipPath string, sizeKB float64, fileCount int, err error) {
	if err = os.MkdirAll(outputDir, 0o755); err != nil {
		return "", 0, 0, err
	}
	base := filepath.Clean(extDir)
	name := safeZipBaseName(info.Name, info.ID)
	zipPath = filepath.Join(outputDir, name)

	f, err := os.Create(zipPath)
	if err != nil {
		return "", 0, 0, err
	}
	defer func() { _ = f.Close() }()

	zw := zip.NewWriter(f)

	err = filepath.WalkDir(base, func(path string, d os.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if d.IsDir() {
			return nil
		}
		rel, err := filepath.Rel(base, path)
		if err != nil {
			return err
		}
		relSlash := filepath.ToSlash(rel)
		if strings.HasPrefix(relSlash, "_metadata") {
			return nil
		}
		fi, err := d.Info()
		if err != nil {
			return err
		}
		hdr, err := zip.FileInfoHeader(fi)
		if err != nil {
			return err
		}
		hdr.Name = relSlash
		hdr.Method = zip.Deflate
		w, err := zw.CreateHeader(hdr)
		if err != nil {
			return err
		}
		rf, err := os.Open(path)
		if err != nil {
			return err
		}
		_, copyErr := io.Copy(w, rf)
		_ = rf.Close()
		if copyErr != nil {
			return copyErr
		}
		fileCount++
		return nil
	})
	if err != nil {
		_ = zw.Close()
		_ = os.Remove(zipPath)
		return "", 0, 0, err
	}
	if err = zw.Close(); err != nil {
		_ = os.Remove(zipPath)
		return "", 0, 0, err
	}
	st, err := os.Stat(zipPath)
	if err != nil {
		return zipPath, 0, fileCount, nil
	}
	return zipPath, float64(st.Size()) / 1024, fileCount, nil
}

// LocLabel 人类可读安装来源。
func LocLabel(info ExtInfo) string {
	if info.Location == nil {
		return "loc=?"
	}
	if s, ok := locNames[*info.Location]; ok {
		return s
	}
	return fmt.Sprintf("loc=%d", *info.Location)
}

// ExportablePair 可导出项。
type ExportablePair struct {
	Info ExtInfo
	Path string
}

// FilterExportable 筛选可导出扩展并解析路径。
func FilterExportable(userData string, all map[string]ExtInfo) (exportable []ExportablePair, skipped []ExtInfo) {
	ids := make([]string, 0, len(all))
	for id := range all {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	for _, id := range ids {
		info := all[id]
		if shouldSkipExport(info) {
			skipped = append(skipped, info)
			continue
		}
		p := ResolveExtensionPath(userData, info)
		if p != "" {
			if st, err := os.Stat(p); err == nil && st.IsDir() {
				exportable = append(exportable, ExportablePair{Info: info, Path: p})
				continue
			}
		}
		skipped = append(skipped, info)
	}
	return exportable, skipped
}
