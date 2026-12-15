# TermCap 命令手册

TermCap 在伪终端中运行程序，把终端输出和时间写入 asciicast v2 格式的 `.cast` 文件。保留这个文件，就可以多次回放、调整节奏或更换模板，无需重新执行命令。

## 用 demo 录制多步教程

下面的教程先显示 TermCap 版本，再展示如何查看回放选项。运行后可得到 `lesson.cast` 和 `lesson.svg`。

```bash
termcap demo -o lesson.cast -g 88x18 --pause 1 --trim --media-output lesson.svg \
  -c 'termcap --version' \
  -c 'termcap replay --help'
termcap replay lesson.cast --speed 1.5 --idle-time-limit 2
```

每个 `-c` 启动一个独立进程。TermCap 按 shell 引号规则拆分参数，直接运行命令。需要管道时可显式使用 `sh -c`，需要在多步间保留工作目录或变量时可用 `record` 录制交互会话。某步失败时，录制保留到该步，并返回这一步的退出码。

`--pause` 设置回放中阅读命令和步骤结果的时间，单位为秒，默认 0.8，范围为 0 到 60。它不会让实际执行等待。回放的 `--idle-time-limit` 同样以秒计。

**分享前检查内容。** `demo` 会显示每条命令和参数。请使用示例数据，避免把口令、令牌或私有路径写入命令或输出。终端回显的输入也会被录制。

## 用 exec 包装一条命令

```bash
termcap exec -o check.cast -- python3 --version
termcap exec -o hello.cast --show-command --trim --render svg -- python3 -c 'print("hello")'
```

把 TermCap 选项放在 `--` 前面，后面照常写程序名和参数。`exec` 默认只录制终端输出，不另存命令行参数。加 `--show-command` 会在回放中显示命令。程序自行打印的参数仍会出现在录制里。

`exec` 返回子进程退出码。若命令成功但媒体导出失败，退出码为 1，原始 CAST 仍可用。`--render svg` 或 `--render gif` 在 CAST 旁生成同名文件。也可用 `--media-output` 指定另一个输出路径。

`exec` 和 `demo` 支持重复传入 `--env-script FILE`，在每条命令前加载可信的 Bash 脚本。使用 `--no-env-script` 可跳过这些脚本和自动配置的脚本。子进程仍会继承当前环境。

## 用 record 录制交互会话

```bash
termcap record -g 80x24 session.cast
```

在新 shell 中执行操作，输入 `exit` 或按 Ctrl+D 结束。只想录制单个程序时可用 `termcap record -c 'python3 --version' version.cast`。

`-g` 指定录制时的列数和行数。若长行在录制时已经折行，请增加列数再录制。若输出滚动过快，可以增加行数。

## 重新导出动画或静帧

```bash
termcap render lesson.cast tutorial.svg --trim -t window_frame -m 17 -M 2000 -D 1200
termcap render lesson.cast tutorial.gif --trim --speed 1.5
termcap svg2gif tutorial.svg from-svg.gif --loop 0
termcap render lesson.cast frames --still-frames
```

- `--trim` 统计所有帧的可见范围，统一裁掉右侧和底部空白，保留光标、宽字符和有背景色的单元格。原始 CAST 和换行保持不变。此选项仅用于从 CAST 导出 SVG 动画或 GIF。与 `exec` 或 `demo` 一起使用时，须指定 `--render` 或 `--media-output`。
- `-m` 合并间隔过短的更新，`-M` 限制长时间停顿，`-D` 控制末帧停留时间。三者都以毫秒计。设为 `-D 0` 时仍保留一个最短帧。
- GIF 导出需要 Chrome。首次使用时，Selenium 可能需要联网获取匹配的 ChromeDriver。离线时请预先将匹配的 `chromedriver` 加入 `PATH`。`--loop 0` 表示无限循环，`--fps` 用于缺少离散关键帧的 SVG。
- `--still-frames` 将逐帧 SVG 写到指定目录。用 `termcap template list` 查看可用模板，`termcap config show` 查看当前设置。

用 `termcap --tree` 查看命令树，用 `termcap demo --help` 等命令查看选项。另见[模板手册](termcap-templates.md)。
