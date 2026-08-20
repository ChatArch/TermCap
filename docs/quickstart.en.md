# Quick Start

<div class="grid cards" markdown>

-   **Interactive capture**

    Enter a child shell, run multiple commands, and finish with `exit` or ++ctrl+d++.

-   **Single-command capture**

    Use `-c` for scripts, tests, or one-shot commands. Capture ends when the command exits.

-   **Command-wrapper capture**

    Use `termcap exec -- <command>` as a sandbox-like wrapper that runs the command and saves CAST/SVG/GIF output.

-   **Media export**

    Render one `.cast` file as SVG, GIF, or a directory of still SVG frames.

</div>

## Install

TermCap supports Linux, macOS, and BSD and requires Python 3.10 or newer. GIF export also needs a working Google Chrome installation; TermCap prepares and caches ChromeDriver on first use.

```bash
python -m pip install termcap
termcap --version
```

## See the complete result first

Both images come from the same terminal recording. TermCap first produces a scalable animated SVG, then exports the GIF deterministically from the same timeline.

### SVG animation

<p align="center">
  <a href="../../assets/examples/quickstart.svg">
    <img src="../../assets/examples/quickstart.svg" width="100%" alt="TermCap SVG quick-start example">
  </a>
</p>

### GIF export

<p align="center">
  <a href="../../assets/examples/quickstart.gif">
    <img src="../../assets/examples/quickstart.gif" width="100%" alt="TermCap GIF quick-start example">
  </a>
</p>

[See the generator script and complete commands](examples/index.md#reproducible-svg-gif)

## Capture a terminal

### Interactive shell

```bash
termcap record demo.cast -g 80x20
```

Run commands normally inside the child shell, then finish with:

```bash
exit
```

### One command

```bash
termcap record tests.cast -g 100x24 -c "python -m pytest -q"
```

Command mode keeps reading the PTY until the child exits and drains buffered output, including short-lived commands.

### Command-wrapper capture { #command-wrapper-capture }

When you want TermCap to sit in front of the original command like `codex exec` or a sandbox wrapper, use `exec`:

```bash
termcap exec -g 96x16 \
  -o hello.cast \
  --media-output hello.svg \
  -- python3 -c 'print("hello from termcap exec")'
```

`exec` runs the command after `--`, saves the `.cast`, and renders SVG/GIF when `--media-output` or `--render` is provided. The child exit code becomes the `termcap exec` exit code, so CI and agent pipelines can still detect failures.

### Default execution environment entry

TermCap is part of the Chat series, so the default execution environment is managed through ChatEnv. Installing TermCap registers a `termcap` config type; put scripts that must be sourced into the ChatEnv active profile:

```bash
chatenv init -t termcap
chatenv set TERMCAP_EXEC_ENV_SCRIPTS='~/.nvm/nvm.sh:~/.local/bin/team-env.sh'
```

`TERMCAP_EXEC_ENV_SCRIPTS` uses the system path separator; on Linux/macOS this is `:`. For a legacy single-entry setting, use `TERMCAP_EXEC_ENV_SCRIPT`.

TermCap also keeps a ChatArch convention entry point that works without editing ChatEnv:

```text
$CHATARCH_HOME/config/termcap/exec-env.sh
$CHATARCH_HOME/config/termcap/exec-env.d/*.sh
```

`termcap exec` sources `exec-env.sh` first, then sorted `exec-env.d/*.sh` files. Disable default environment loading for one run with:

```bash
termcap exec --no-env-script -- pwd
```

For one-off scripts, repeat `--env-script`:

```bash
termcap exec --env-script ~/.nvm/nvm.sh --env-script ./project-env.sh -- node -v
```

For multi-step flows, put the steps in a script and capture the script entry point:

```bash
termcap exec -g 100x20 \
  --media-output workflow.svg \
  -- bash scripts/demo-workflow.sh
```

The script can control `sleep` intervals, checkpoints, and commands. TermCap records the real PTY behavior; it does not claim extra process isolation or permission sandboxing.

## Replay a CAST

```bash
termcap replay demo.cast
termcap replay demo.cast --speed 2
termcap replay demo.cast --idle-time-limit 2
```

## Render SVG

```bash
termcap render demo.cast demo.svg
```

Choose a template:

```bash
termcap render demo.cast demo.svg -t window_frame
```

Write independent still frames:

```bash
termcap render demo.cast demo_frames --still-frames
```

## Export GIF

Convert CAST directly to GIF:

```bash
termcap render demo.cast demo.gif --format gif
```

Convert an existing SVG:

```bash
termcap svg2gif demo.svg demo.gif
```

Change playback speed and looping:

```bash
termcap svg2gif demo.svg demo-fast.gif --speed 2 --loop 0
```

When a TermCap SVG exposes discrete terminal keyframes, `--fps` does not create duplicate frames. It is used only as a fallback for generic SVG animations without recognizable keyframes.

## Next

- [Inspect the complete CLI tree](cli-tree.md)
- [Understand capture and rendering](rendering.md)
- [Choose or build a template](templates.md)
