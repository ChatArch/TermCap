# Changelog

本文档记录 TermCap 的用户可见变更。

## 0.2.6 — 2026-12-15

- 修复 SVG 视口尺寸与浏览器布局不一致导致的底部文字缺失。GIF 直接按独立 SVG 的原始窗口截图，保留终端末行、标题栏和边框。
- 检查每帧完整性，异常时从冻结的视口重取。修正透明圆角的 GIF 调色板，避免黑色终端背景被误清除。
- 默认示例保留完整画布，提供同尺寸 SVG 和 GIF。只有显式使用 `--trim` 时才收紧画布。

## 0.2.5 — 2026-12-15

- 新增 `termcap demo -c ... -c ...`，可将多个独立命令、回放停顿和实际输出录成一个教程。首个失败会终止后续步骤。新增 `--tree` 和 `--tree-brief`。
- `exec --show-command` 可将命令行写入录屏。默认省略参数，录制状态写入标准错误。`record -c` 也会返回子程序退出码。新建的 CAST 默认仅当前用户可读写。
- `demo`、`exec` 和 `render` 可在 CAST 转动画时用 `--trim` 裁掉所有帧都未使用的右侧和底部空间。原始录屏保留完整尺寸。
- 修复 PTY 启动尺寸、管道 EOF、短写、宽字符换行、零宽字符后丢字、亮洋红背景、零循环延迟漏末帧及播放器模板时间轴。
- 修复 SVG 相对尺寸和高像素密度下的 GIF 裁切。改为在各离散帧中点采样，保留极短末帧。ChromeDriver 优先使用 PATH，其次使用 Selenium Manager。
- 配置与自定义模板使用 `$CHATARCH_HOME/config/termcap`。未指定环境变量时默认根目录为 `~/.chatarch`，首次使用会从旧的系统配置目录复制已有设置和模板，保留原文件。

## 0.2.4 — 2026-08-20

### 新增

- 接入 ChatEnv：新增 `termcap.chatenv_config` provider，并在 `chatenv.configs` entry point 注册 `TermCap` schema。
- `termcap exec` 支持通过 ChatEnv active profile 管理默认执行环境：`TERMCAP_EXEC_ENV_SCRIPTS`、`TERMCAP_EXEC_ENV_SCRIPT`、`TERMCAP_EXEC_AUTO_CHATARCH_ENV`。
- 新增 ChatArch 默认入口：自动 source `$CHATARCH_HOME/config/termcap/exec-env.sh` 和 `$CHATARCH_HOME/config/termcap/exec-env.d/*.sh`。
- `termcap exec --env-script` 支持重复传入多个脚本；新增 `--no-env-script` 禁用默认入口。
- `termcap config set` 支持 TOML 数组值，便于写入 `exec.default_env_scripts`。

### 变更

- TermCap 作为 Chat 系列项目改为依赖 `chatenv`，最低 Python 版本提升到 3.10。

## 0.2.3 — 2026-08-20

### 新增

- 新增 `termcap exec -- <command>` 命令包装入口：运行原命令、保存 asciicast v2，并可通过 `--render` 或 `--media-output` 同步导出 SVG/GIF。
- `termcap exec` 会透传子命令 exit code，便于 CI、agent 流水线和脚本验收直接判断成败。
- 新增 exec wrapper 示例 SVG，并在 README、MkDocs 首页、快速开始、示例、CLI 树、能力边界、录制与渲染说明和手册页同步中英文文档。

### 修复

- 录制器现在会把子进程退出状态返回给调用方。
- 子进程 `execvp` 失败时返回 127/126，避免错误路径落入父进程录制逻辑。

## 0.2.2 — 2026-07-31

### 文档

- 新增可复现的终端录制脚本及配套 SVG/GIF 资产。
- 在 README、文档首页、快速开始和示例页嵌入当前工具链生成的视觉示例与完整命令。

## 0.2.1 — 2026-07-29

### 新增

- 新增 `termcap svg2gif`，支持将动画 SVG 导出为 GIF。
- 扩展 `termcap render`，支持 CAST→GIF 和 SVG→GIF。
- 新增 `--speed`、`--fps`、`--loop` GIF 控制参数。
- 新增 Chrome 支持的离散关键帧浏览器验收测试。
- 新增 ChatArch MkDocs 中英文文档入口、CLI 树、快速开始、渲染说明和能力边界。

### 修复

- 修复 Selenium outer window 与 viewport 高度不同导致 GIF 底部被裁切的问题。
- 修复 CSS delay 与 WAAPI current time 重复推进导致关键帧丢失的问题。
- 修复百分比关键帧边界向下取整导致下一帧未生效的问题。
- 修复 `record -c` 在 stdin EOF 时饿死 PTY 读取、生成空 CAST 的问题。
- 修复子进程退出后未 drain PTY 最终输出的问题。
- 修复 PyPI wheel 不包含内置 SVG 模板的问题。

### 变更

- TermCap SVG 使用离散关键帧采样；普通 SVG 才回退到固定 FPS。
- 截图前等待字体加载和双 `requestAnimationFrame`，并严格校验截图像素尺寸。
- 发布工作流切换到 PyPI Trusted Publisher/OIDC，不再使用长期 `PYPI_API_TOKEN`。
- 文档站切换到 ChatArch Pages 路径 `https://arch.gh.wzhecnu.cn/TermCap/`。
