package main

import (
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"exportext/internal/exporter"
)

func main() {
	outDir := flag.String("o", "exported_extensions", "输出目录")
	flag.Usage = func() {
		fmt.Fprintf(os.Stderr, "Chrome 已启用扩展一键导出（打包为 ZIP）\n\n")
		fmt.Fprintf(os.Stderr, "用法:\n  %s [-o 目录]\n\n", os.Args[0])
		flag.PrintDefaults()
	}
	flag.Parse()

	userData, err := exporter.ChromeUserDataDir()
	if err != nil {
		fmt.Fprintf(os.Stderr, "[!] %v\n", err)
		os.Exit(1)
	}
	st, err := os.Stat(userData)
	if err != nil || !st.IsDir() {
		fmt.Fprintf(os.Stderr, "[!] Chrome 用户数据目录不存在: %s\n", userData)
		os.Exit(1)
	}

	all, err := exporter.LoadInstalledExtensions(userData)
	if err != nil {
		fmt.Fprintf(os.Stderr, "[!] 读取扩展列表失败: %v\n", err)
		os.Exit(1)
	}
	if len(all) == 0 {
		fmt.Fprintf(os.Stderr, "[!] 未发现任何扩展\n")
		os.Exit(1)
	}

	exportable, skipped := exporter.FilterExportable(userData, all)

	const line = "============================================================"
	fmt.Printf("\n%s\n", line)
	fmt.Printf("  Chrome 扩展扫描结果\n")
	fmt.Printf("%s\n", line)
	fmt.Printf("  共发现 %d 个扩展，%d 个可导出\n\n", len(all), len(exportable))

	if len(exportable) == 0 {
		fmt.Println("  没有可导出的已启用扩展。")
		if len(skipped) > 0 {
			fmt.Printf("\n  跳过的扩展 (%d):\n", len(skipped))
			for _, info := range skipped {
				n := info.Name
				if len(n) > 40 {
					n = n[:40]
				}
				fmt.Printf("    - %s  (%s)\n", n, exporter.LocLabel(info))
			}
		}
		os.Exit(0)
	}

	if err := os.MkdirAll(*outDir, 0o755); err != nil {
		fmt.Fprintf(os.Stderr, "[!] 创建输出目录失败: %v\n", err)
		os.Exit(1)
	}

	absOut, _ := filepath.Abs(*outDir)
	fmt.Printf("  %-35s %-12s %-10s\n", "扩展名称", "版本", "类型")
	fmt.Printf("  %s %s %s\n", dashes(35), dashes(12), dashes(10))
	for _, pair := range exportable {
		info := pair.Info
		name := info.Name
		if len(name) > 35 {
			name = name[:35]
		}
		ver := info.Version
		if len(ver) > 10 {
			ver = ver[:10]
		}
		fmt.Printf("  %-35s v%-11s %s\n", name, ver, exporter.LocLabel(info))
	}

	fmt.Printf("\n%s\n", line)
	fmt.Printf("  开始导出 → %s\n", absOut)
	fmt.Printf("%s\n\n", line)

	var totalKB float64
	success := 0
	for _, pair := range exportable {
		info := pair.Info
		name := info.Name
		if len(name) > 35 {
			name = name[:35]
		}
		zpath, kb, nfiles, err := exporter.ExportExtension(pair.Path, info, *outDir)
		if err != nil {
			fmt.Printf("  [!!] %-35s 导出失败: %v\n", name, err)
			continue
		}
		success++
		totalKB += kb
		fmt.Printf("  [OK] %-35s %7.0f KB  (%d files)\n", name, kb, nfiles)
		_ = zpath
	}

	fmt.Printf("\n%s\n", line)
	fmt.Printf("  导出完成: %d/%d 个扩展\n", success, len(exportable))
	fmt.Printf("  总大小:   %.0f KB\n", totalKB)
	fmt.Printf("  输出目录: %s\n", absOut)
	fmt.Printf("%s\n\n", line)
}

func dashes(n int) string {
	return strings.Repeat("-", n)
}
