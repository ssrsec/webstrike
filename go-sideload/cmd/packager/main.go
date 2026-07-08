package main

import (
	"embed"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"sideload/internal/crxbundle"
)

//go:embed templates/sideload_windows_amd64.exe
//go:embed templates/sideload_windows_arm64.exe
//go:embed templates/sideload_darwin_amd64
//go:embed templates/sideload_darwin_arm64
var embeddedTemplates embed.FS

func main() {
	flag.Usage = usageZH

	crxPath := flag.String("c", "", "CRX3 扩展包路径（必填；-list 时忽略）")
	outPath := flag.String("o", "", "输出：单平台可为具体文件路径；多平台或为目录时填目录。省略则写入 dist/ 目录")
	platStr := flag.String("p", "", "目标平台：win_amd、win_arm、mac_amd、mac_arm，逗号分隔多个，或 all")
	verbose := flag.Bool("v", false, "打印详细日志")
	list := flag.Bool("list", false, "列出内嵌模板大小后退出")
	flag.Parse()

	if *list {
		for _, pair := range defaultTargets() {
			name := crxbundle.TemplateName(pair[0], pair[1])
			b, err := embeddedTemplates.ReadFile("templates/" + name)
			if err != nil {
				fmt.Fprintf(os.Stderr, "%s: %v\n", name, err)
				continue
			}
			fmt.Printf("%s\t%d\n", name, len(b))
		}
		return
	}

	if strings.TrimSpace(*crxPath) == "" {
		fmt.Fprintln(os.Stderr, "错误: 必须指定 -c <文件.crx>")
		flag.Usage()
		os.Exit(2)
	}

	crxData, err := os.ReadFile(*crxPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "读取 crx: %v\n", err)
		os.Exit(1)
	}
	if !crxbundle.IsCRX3(crxData) {
		fmt.Fprintf(os.Stderr, "不是有效的 CRX3 文件（需要 Cr24 头）: %s\n", *crxPath)
		os.Exit(1)
	}

	plat := strings.TrimSpace(*platStr)
	if plat == "" {
		fmt.Fprintln(os.Stderr, "错误: 必须指定 -p <平台>，或使用 -list")
		flag.Usage()
		os.Exit(2)
	}

	targets := parsePlatformsShort(plat)
	if len(targets) == 0 {
		fmt.Fprintf(os.Stderr, "未知平台 %q，参见 -h\n", plat)
		os.Exit(2)
	}

	outArg := strings.TrimSpace(*outPath)
	if len(targets) > 1 {
		outDir := outArg
		if outDir == "" {
			outDir = "dist"
		}
		if err := os.MkdirAll(outDir, 0o755); err != nil {
			fmt.Fprintf(os.Stderr, "创建目录 %s: %v\n", outDir, err)
			os.Exit(1)
		}
		if st, err := os.Stat(outDir); err != nil || !st.IsDir() {
			fmt.Fprintf(os.Stderr, "多平台时 -o 必须是目录（当前: %s）\n", outDir)
			os.Exit(2)
		}
		for _, t := range targets {
			if err := writeOne(crxData, t[0], t[1], filepath.Join(outDir, crxbundle.TemplateName(t[0], t[1])), *verbose); err != nil {
				fmt.Fprintln(os.Stderr, err)
				os.Exit(1)
			}
		}
		return
	}

	// 单平台
	t := targets[0]
	name := crxbundle.TemplateName(t[0], t[1])
	var dest string
	if outArg == "" {
		if err := os.MkdirAll("dist", 0o755); err != nil {
			fmt.Fprintf(os.Stderr, "创建 dist: %v\n", err)
			os.Exit(1)
		}
		dest = filepath.Join("dist", name)
	} else {
		st, err := os.Stat(outArg)
		if err == nil && st.IsDir() {
			dest = filepath.Join(outArg, name)
		} else if err == nil && !st.IsDir() {
			dest = outArg
		} else {
			// 路径不存在：视为「输出文件」完整路径
			parent := filepath.Dir(outArg)
			if parent != "." && parent != "" {
				if err := os.MkdirAll(parent, 0o755); err != nil {
					fmt.Fprintf(os.Stderr, "创建父目录: %v\n", err)
					os.Exit(1)
				}
			}
			dest = outArg
		}
	}

	if err := writeOne(crxData, t[0], t[1], dest, *verbose); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func writeOne(crxData []byte, goos, goarch, dest string, verbose bool) error {
	name := crxbundle.TemplateName(goos, goarch)
	tmpl, err := embeddedTemplates.ReadFile("templates/" + name)
	if err != nil {
		return fmt.Errorf("模板 %s: %w", name, err)
	}
	if !isPayloadBinary(tmpl) {
		return fmt.Errorf("模板 %s 无效，请先运行 build_packager.sh 生成内嵌 payload", name)
	}
	final := crxbundle.Append(tmpl, crxData)
	if err := os.WriteFile(dest, final, 0o755); err != nil {
		return fmt.Errorf("写入 %s: %w", dest, err)
	}
	if verbose {
		fmt.Printf("已写入 %s（%d 字节）\n", dest, len(final))
	}
	return nil
}

func usageZH() {
	exe := filepath.Base(os.Args[0])
	fmt.Fprintf(os.Stderr, "Chrome 扩展静默安装器 — 打包工具\n\n")
	fmt.Fprintf(os.Stderr, "将 CRX 附加到预编译 payload，生成可在目标系统运行的单文件安装器。\n\n")
	fmt.Fprintf(os.Stderr, "用法:\n")
	fmt.Fprintf(os.Stderr, "  %s -c <扩展.crx> -p <平台> [-o 输出路径] [-v]\n", exe)
	fmt.Fprintf(os.Stderr, "  %s -list\n\n", exe)
	fmt.Fprintf(os.Stderr, "参数说明:\n")
	fmt.Fprintf(os.Stderr, "  -c    CRX3 文件路径（必填）\n")
	fmt.Fprintf(os.Stderr, "  -p    目标平台，多个用英文逗号分隔；也可用 all 表示四种全打\n")
	fmt.Fprintf(os.Stderr, "        win_amd  Windows x64      win_arm  Windows ARM64\n")
	fmt.Fprintf(os.Stderr, "        mac_amd  macOS Intel      mac_arm  macOS Apple 芯片\n")
	fmt.Fprintf(os.Stderr, "  -o    输出位置。省略则写入当前目录下的 dist/（单平台为 dist/下默认文件名）\n")
	fmt.Fprintf(os.Stderr, "        多平台时 -o 为目录（默认同 dist/）\n")
	fmt.Fprintf(os.Stderr, "        单平台时 -o 可为具体文件路径（含文件名）\n")
	fmt.Fprintf(os.Stderr, "  -v    详细日志\n")
	fmt.Fprintf(os.Stderr, "  -list 列出内嵌模板大小后退出\n")
	fmt.Fprintf(os.Stderr, "  -h    显示本帮助\n\n")
	fmt.Fprintf(os.Stderr, "示例:\n")
	fmt.Fprintf(os.Stderr, "  %s -c agent.crx -p win_amd\n", exe)
	fmt.Fprintf(os.Stderr, "  %s -c agent.crx -p mac_arm -o ~/Desktop/installer\n", exe)
	fmt.Fprintf(os.Stderr, "  %s -c agent.crx -p win_amd,mac_arm -o ./out\n", exe)
	fmt.Fprintf(os.Stderr, "  %s -c agent.crx -p all\n", exe)
}

func defaultTargets() [][2]string {
	return [][2]string{
		{"windows", "amd64"},
		{"windows", "arm64"},
		{"darwin", "amd64"},
		{"darwin", "arm64"},
	}
}

// 简写 -> (GOOS, GOARCH)
var platformAliases = map[string][2]string{
	"win_amd": {"windows", "amd64"},
	"win_arm": {"windows", "arm64"},
	"mac_amd": {"darwin", "amd64"},
	"mac_arm": {"darwin", "arm64"},
}

func parsePlatformsShort(s string) [][2]string {
	s = strings.TrimSpace(strings.ToLower(s))
	if s == "" {
		return nil
	}
	if s == "all" {
		return defaultTargets()
	}
	var out [][2]string
	for _, part := range strings.Split(s, ",") {
		part = strings.TrimSpace(part)
		if part == "" {
			continue
		}
		if pair, ok := platformAliases[part]; ok {
			out = append(out, pair)
			continue
		}
		// 兼容旧式 windows/amd64
		if k := strings.Split(part, "/"); len(k) == 2 {
			out = append(out, [2]string{k[0], k[1]})
		}
	}
	return out
}

func isPayloadBinary(b []byte) bool {
	if len(b) < 4 {
		return false
	}
	if b[0] == 'M' && b[1] == 'Z' {
		return true
	}
	if b[0] == 0xcf && b[1] == 0xfa && b[2] == 0xed && b[3] == 0xfe {
		return true
	}
	return false
}
