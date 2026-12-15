# 快速开始

<div class="grid cards" markdown>

-   **交互式录制**

    进入子 shell，自由执行多条命令，使用 `exit` 或 ++ctrl+d++ 结束。

-   **单命令录制**

    使用 `-c` 录制脚本、测试或一次性命令，命令退出后自动结束。

-   **命令包装录制**

    使用 `termcap exec -- <command>` 执行原命令，并自动保存 CAST/SVG/GIF。

-   **媒体导出**

    同一个 `.cast` 可以输出 SVG、GIF 或静态 SVG 帧。

</div>

## 安装

TermCap 支持 Linux、macOS 和 BSD，需要 Python 3.10 或更高版本。GIF 导出还需要本机可用的 Google Chrome；优先使用 PATH 上匹配的 ChromeDriver，否则由 Selenium Manager 查找和缓存驱动，首次下载需要联网。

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

[![三条真实 CLI 命令的录制结果](assets/examples/tour.gif)](assets/examples/tour.svg)

- 每个 `-c` 启动独立进程。引号可以把带空格的参数组合起来。管道、重定向和变量展开需要显式调用 shell。想保留 `cd` 等环境变化时，用 `termcap record session.cast` 进入同一个交互 shell。
- `--pause 1.2` 让回放在每条命令显示后、下一步开始前分别停留 1.2 秒，默认 0.8 秒。执行时无需等待。遇到失败会停止后续步骤，保留已录制的 CAST 并返回子进程的退出码。
- `--trim` 依据所有帧裁掉右侧和底部的空白。原始 CAST 仍保留完整终端尺寸。用 `termcap render tour.cast compact.svg --trim -t window_frame` 可以重新导出，无需再执行命令。
- 子进程的标准输出和错误输出在 PTY 中合并。TermCap 自身的录制提示写到标准错误。可以给 `demo` 和 `exec` 加 `--no-env-script` 禁用启动脚本。

只执行可信的命令。`demo` 和 `exec --show-command` 会明文记录命令参数。所有模式都可能录到终端回显、文件路径和输出中的秘密。浏览器可能运行 SVG 内的脚本，请使用可信的 SVG 和模板。

单条命令用 `termcap exec --show-command -o help.cast --render gif -- termcap --help`。
去掉 `--show-command` 可省略命令行。两种模式都会保留终端可见输出，分享前请检查敏感信息。

## 先看完整结果

下面两张图来自同一份终端录制：先生成可缩放的动画 SVG，再从同一时间轴确定性导出 GIF。

### SVG 动画

<p align="center">
  <a href="../assets/examples/quickstart.svg">
    <img src="../assets/examples/quickstart.svg" width="100%" alt="TermCap SVG 快速示例">
  </a>
</p>

### GIF 导出

<p align="center">
  <a href="../assets/examples/quickstart.gif">
    <img src="../assets/examples/quickstart.gif" width="100%" alt="TermCap GIF 快速示例">
  </a>
</p>

[查看生成脚本和完整命令](examples/index.md#reproducible-svg-gif)

## 录制终端 { #capture-terminal }

### 交互式 shell

```bash
termcap record demo.cast -g 80x20
```

进入子 shell 后正常执行命令；完成时运行：

```bash
exit
```

### 单条命令

```bash
termcap record tests.cast -g 100x24 -c "python -m pytest -q"
```

`-c` 模式会继续读取 PTY 直到子进程退出并把剩余输出 drain 完成，适合短命令和自动化验收。

### 命令包装录制 { #command-wrapper-capture }

如果希望像 `codex exec` 或 sandbox wrapper 一样把 TermCap 放在原命令前面，用 `exec`：

```bash
termcap exec -g 96x16 \
  -o hello.cast \
  --media-output hello.svg \
  -- python3 -c 'print("hello from termcap exec")'
```

`exec` 会运行 `--` 后面的原命令，保存 `.cast`，并在指定 `--media-output` 或 `--render` 时同步渲染 SVG/GIF。子命令的 exit code 会原样作为 `termcap exec` 的 exit code，方便 CI 或 agent 流水线判断成败。

### 默认执行环境入口

TermCap 是 Chat 系列项目，默认执行环境按 ChatEnv 管理。安装 TermCap 后会注册 `termcap` 配置类型，可以把需要提前 source 的脚本写进 ChatEnv active profile：

```bash
chatenv init -t termcap
chatenv set TERMCAP_EXEC_ENV_SCRIPTS='~/.nvm/nvm.sh:~/.local/bin/team-env.sh'
```

`TERMCAP_EXEC_ENV_SCRIPTS` 使用系统 path separator；Linux/macOS 下是 `:`。如果只需要一个兼容旧入口，也可以设置 `TERMCAP_EXEC_ENV_SCRIPT`。

同时保留一个 ChatArch 约定入口，不需要写 ChatEnv 也能生效：

```text
$CHATARCH_HOME/config/termcap/exec-env.sh
$CHATARCH_HOME/config/termcap/exec-env.d/*.sh
```

`termcap exec` 会按顺序 source `exec-env.sh`，再按文件名排序 source `exec-env.d/*.sh`。如果某次执行不想加载默认入口：

```bash
termcap exec --no-env-script -- pwd
```

临时指定脚本可以重复使用 `--env-script`：

```bash
termcap exec --env-script ~/.nvm/nvm.sh --env-script ./project-env.sh -- node -v
```

多步操作可以先写成脚本，再录制脚本入口：

```bash
termcap exec -g 100x20 \
  --media-output workflow.svg \
  -- bash scripts/demo-workflow.sh
```

脚本内部可自由安排 `sleep` 间隔、检查点和多条命令；TermCap 当前只记录真实 PTY 行为，不声明额外隔离或权限沙箱。

## 重放 CAST

```bash
termcap replay demo.cast
termcap replay demo.cast --speed 2
termcap replay demo.cast --idle-time-limit 2
```

## 渲染 SVG

```bash
termcap render demo.cast demo.svg
```

指定模板：

```bash
termcap render demo.cast demo.svg -t window_frame
```

输出独立静态帧：

```bash
termcap render demo.cast demo_frames --still-frames
```

## 导出 GIF

CAST 直接转 GIF：

```bash
termcap render demo.cast demo.gif --format gif
```

已有 SVG 转 GIF：

```bash
termcap svg2gif demo.svg demo.gif
```

速度和循环：

```bash
termcap svg2gif demo.svg demo-fast.gif --speed 2 --loop 0
```

TermCap SVG 含离散终端关键帧时，`--fps` 不会制造重复帧；只有普通 SVG 缺少可识别关键帧时，才使用 `--fps` 进行回退采样。

## 下一步

- [查看完整 CLI 树](cli-tree.md)
- [理解录制与渲染链路](rendering.md)
- [选择或制作模板](templates.md)
