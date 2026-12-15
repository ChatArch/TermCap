# TermCap

[![测试](https://github.com/ChatArch/TermCap/actions/workflows/ci.yml/badge.svg)](https://github.com/ChatArch/TermCap/actions/workflows/ci.yml)
[![文档](https://github.com/ChatArch/TermCap/actions/workflows/deploy.yml/badge.svg)](https://arch.gh.wzhecnu.cn/TermCap/)
[![PyPI](https://img.shields.io/pypi/v/termcap.svg)](https://pypi.org/project/termcap/)

TermCap 是一个 Python 终端录制与渲染工具：把 PTY 会话保存为 asciicast v2，并输出 SVG 动画、静态 SVG 帧或 GIF。

- [完整文档](https://arch.gh.wzhecnu.cn/TermCap/)
- [快速开始](https://arch.gh.wzhecnu.cn/TermCap/quickstart/)
- [CLI 树](https://arch.gh.wzhecnu.cn/TermCap/cli-tree/)
- [录制与渲染](https://arch.gh.wzhecnu.cn/TermCap/rendering/)
- [英文版](README.en.md)

## 核心能力

- 交互 shell 与单命令 PTY 录制
- `exec` wrapper：运行原命令时自动保存 CAST，并可直接渲染 SVG/GIF
- ChatEnv profile 可管理默认执行环境，自动 source ChatArch 入口脚本
- 兼容 asciinema 的 `.cast` 格式
- ANSI 颜色、光标、文本样式和宽字符渲染
- 模板化 SVG 动画与 16 套内置主题
- CAST→SVG、CAST→GIF、SVG→GIF
- 关键帧确定性采样和 Chrome viewport 自动校正

<p align="center">
  <a href="docs/examples/index.md">
    <img src="docs/assets/examples/quickstart.gif" width="80%" alt="TermCap 终端录制导出 GIF 示例">
  </a>
</p>

<p align="center">
  <a href="docs/assets/examples/quickstart.svg">查看 SVG</a> ·
  <a href="docs/examples/index.md">查看完整生成命令</a>
</p>

## 安装

TermCap 支持 Linux、macOS 和 BSD，需要 Python 3.10 或更高版本。GIF 导出需要 Google Chrome。

```bash
python -m pip install -U termcap
termcap --version
termcap --tree-brief
```

## 录一段 CLI 教程

```bash
termcap demo -g 72x14 -t window_frame -o tour.cast --render svg \
  -c 'termcap --version' \
  -c 'termcap config get general default_template' \
  -c 'termcap config get general default_geometry'
termcap svg2gif tour.svg tour.gif
```

保留原始终端尺寸时，省略 `--trim`。这里的 72 列 × 14 行占 576×238 像素，加上窗口边框后，`tour.svg` 和 `tour.gif` 同为 623×319 像素。

每条命令执行一次。回放时先看到命令，稍作停顿后出现真实输出。把各个 `-c` 换成自己的 CLI 即可。用 `termcap replay tour.cast` 重放，或分享 `tour.gif`。

单条命令用 `termcap exec --show-command -o help.cast --render gif -- termcap --help`。
去掉 `--show-command` 可省略命令行。两种模式都会保留终端可见输出，分享前请检查敏感信息。

## 最短工作流

```bash
termcap record demo.cast -g 80x20
termcap render demo.cast demo.svg
termcap render demo.cast demo.gif --format gif
```

录制单条命令：

```bash
termcap record tests.cast -g 100x24 -c "python -m pytest -q"
```

像命令 wrapper 一样执行并录制，同时渲染 SVG：

```bash
termcap exec -g 96x16 --media-output hello.svg -- python3 -c 'print("hello")'
```

配置默认执行环境入口：

```bash
mkdir -p ~/.chatarch/config/termcap/exec-env.d
printf 'source ~/.nvm/nvm.sh\n' > ~/.chatarch/config/termcap/exec-env.sh
chatenv set TERMCAP_EXEC_ENV_SCRIPTS='~/.chatarch/config/termcap/exec-env.sh'
```

已有 SVG 转 GIF：

```bash
termcap svg2gif demo.svg demo.gif --speed 1 --loop 0
```

## 文档开发

```bash
python -m pip install -e '.[dev,docs]'
mkdocs serve
mkdocs build --strict
```

## 许可证

MIT License
