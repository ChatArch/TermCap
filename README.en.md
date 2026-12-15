# TermCap

[![Tests](https://github.com/ChatArch/TermCap/actions/workflows/ci.yml/badge.svg)](https://github.com/ChatArch/TermCap/actions/workflows/ci.yml)
[![Docs](https://github.com/ChatArch/TermCap/actions/workflows/deploy.yml/badge.svg)](https://arch.gh.wzhecnu.cn/TermCap/)
[![PyPI](https://img.shields.io/pypi/v/termcap.svg)](https://pypi.org/project/termcap/)

TermCap is a Python terminal capture and rendering tool. It records PTY sessions as asciicast v2 and exports SVG animations, still SVG frames, or GIF files.

- [Documentation](https://arch.gh.wzhecnu.cn/TermCap/en/)
- [Quick start](https://arch.gh.wzhecnu.cn/TermCap/en/quickstart/)
- [CLI tree](https://arch.gh.wzhecnu.cn/TermCap/en/cli-tree/)
- [Capture and rendering](https://arch.gh.wzhecnu.cn/TermCap/en/rendering/)
- [中文版](README.md)

## Core capabilities

- interactive shell and single-command PTY capture
- `exec` wrapper that runs the original command, saves CAST, and can render SVG/GIF directly
- ChatEnv profiles can manage the default execution environment and source ChatArch entry scripts
- asciinema-compatible `.cast` files
- ANSI color, cursor, text-style, and wide-character rendering
- template-based SVG animation with 16 built-in themes
- CAST→SVG, CAST→GIF, and SVG→GIF
- deterministic keyframe sampling and automatic Chrome viewport correction

<p align="center">
  <a href="docs/examples/index.en.md">
    <img src="docs/assets/examples/quickstart.gif" width="80%" alt="TermCap terminal capture to GIF example">
  </a>
</p>

<p align="center">
  <a href="docs/assets/examples/quickstart.svg">View SVG</a> ·
  <a href="docs/examples/index.en.md">View complete generation commands</a>
</p>

## Install

TermCap supports Linux, macOS, and BSD and requires Python 3.10 or newer. GIF export requires Google Chrome.

```bash
python -m pip install -U termcap
termcap --version
termcap --tree-brief
```

## Record a CLI tutorial

```bash
termcap demo -g 72x14 -t window_frame -o tour.cast --render svg \
  -c 'termcap --version' \
  -c 'termcap config get general default_template' \
  -c 'termcap config get general default_geometry'
termcap svg2gif tour.svg tour.gif
```

Keep the full terminal by omitting `--trim`. Here the 72×14 terminal occupies 576×238 pixels. The window frame brings both `tour.svg` and `tour.gif` to 623×319 pixels.

Each step runs once. The recording shows the command, a short pause and the real output. Replace each `-c` with a command of your own. Replay `tour.cast` with `termcap replay tour.cast` or share `tour.gif`.

For a single command use `termcap exec --show-command -o help.cast --render gif -- termcap --help`.
Omit `--show-command` to leave arguments out of the prompt. Both modes record visible output. Review recordings for sensitive data before sharing.

## Shortest workflow

```bash
termcap record demo.cast -g 80x20
termcap render demo.cast demo.svg
termcap render demo.cast demo.gif --format gif
```

Capture one command:

```bash
termcap record tests.cast -g 100x24 -c "python -m pytest -q"
```

Run a command like a wrapper while capturing and rendering SVG:

```bash
termcap exec -g 96x16 --media-output hello.svg -- python3 -c 'print("hello")'
```

Configure the default execution environment entry point:

```bash
mkdir -p ~/.chatarch/config/termcap/exec-env.d
printf 'source ~/.nvm/nvm.sh\n' > ~/.chatarch/config/termcap/exec-env.sh
chatenv set TERMCAP_EXEC_ENV_SCRIPTS='~/.chatarch/config/termcap/exec-env.sh'
```

Convert an existing SVG:

```bash
termcap svg2gif demo.svg demo.gif --speed 1 --loop 0
```

## Documentation development

```bash
python -m pip install -e '.[dev,docs]'
mkdocs serve
mkdocs build --strict
```

## License

MIT License
