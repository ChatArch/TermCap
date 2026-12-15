# Quick Start

<div class="grid cards" markdown>

-   **Interactive capture**

    Enter a child shell, run multiple commands, and finish with `exit` or ++ctrl+d++.

-   **Single-command capture**

    Use `-c` for scripts, tests, or one-shot commands. Capture ends when the command exits.

-   **Command-wrapper capture**

    Use `termcap exec -- <command>` as a wrapper that runs the command and saves CAST/SVG/GIF output.

-   **Media export**

    Render one `.cast` file as SVG, GIF, or a directory of still SVG frames.

</div>

## Install

TermCap supports Linux, macOS, and BSD and requires Python 3.10 or newer. GIF export also needs a working Google Chrome installation; TermCap uses a compatible ChromeDriver from PATH or lets Selenium Manager locate and cache one. The first download requires network access.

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

[![Three real CLI commands in one GIF](assets/examples/tour.gif)](assets/examples/tour.svg)

- Each `-c` starts a separate process. Quotes group arguments. Pipes, redirection, shell variables and `cd` require a shell. Use `termcap record session.cast` for a shared interactive shell.
- `--pause 1.2` inserts 1.2 seconds before each result and between steps on the playback timeline. The default is 0.8 seconds. This adds no sleep to the command. The first failure stops the tutorial, preserves the CAST and returns the child's status.
- `--trim` removes unused space on the right and bottom across all frames. The original CAST keeps its full geometry. Re-export without running the commands again with `termcap render tour.cast compact.svg --trim -t window_frame`.
- The PTY combines child stdout and stderr. TermCap writes its own status to stderr. `--no-env-script` disables startup scripts for both `demo` and `exec`.

Only record trusted commands. `demo` and `exec --show-command` include arguments in plain text. Terminal echo and output, including paths and secrets, may appear in all recordings. Only render SVGs and templates you trust because they can run browser scripts.

For a single command use `termcap exec --show-command -o help.cast --render gif -- termcap --help`.
Omit `--show-command` to leave arguments out of the prompt. Both modes record visible output. Review recordings for sensitive data before sharing.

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
