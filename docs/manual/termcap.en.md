# TermCap command manual

TermCap runs a program in a pseudo-terminal and saves its output and timing in an asciicast v2 `.cast` file. Keep the file to replay the session, change the pace or switch templates without running the program again.

## Record a tutorial with demo

Show the installed version of TermCap, then look up the replay options. This creates `lesson.cast` and `lesson.svg`.

```bash
termcap demo -o lesson.cast -g 88x18 --pause 1 --trim --media-output lesson.svg \
  -c 'termcap --version' \
  -c 'termcap replay --help'
termcap replay lesson.cast --speed 1.5 --idle-time-limit 2
```

Each `-c` starts a separate process. TermCap splits arguments using shell quoting rules and runs the program directly. Use an explicit `sh -c` for pipelines. Use `record` to keep the same shell, working directory and variables between steps. If a step fails, TermCap keeps the recording through that step and returns its exit code.

`--pause` adds reading time for commands and results during playback. It accepts 0 to 60 seconds and defaults to 0.8. The commands run without the extra delay. The replay option `--idle-time-limit` also takes seconds.

**Check the recording before sharing.** `demo` displays every command and argument. Use sample data and keep passwords, tokens and private paths out of commands and output. Input echoed by the terminal is recorded too.

## Wrap one command with exec

```bash
termcap exec -o check.cast -- python3 --version
termcap exec -o hello.cast --show-command --trim --render svg -- python3 -c 'print("hello")'
```

Put TermCap options before `--` and the original command and arguments after it. By default, `exec` records terminal output without saving the command line separately. Add `--show-command` to display it during playback. Arguments printed by the program still appear in the recording.

`exec` returns the child process's exit code. If the command succeeds but media export fails, TermCap exits with code 1 and keeps the CAST file. Use `--render svg` or `--render gif` to write media beside the CAST file with the same base name. Use `--media-output` to choose another path.

Both `exec` and `demo` accept repeated `--env-script FILE` options to source trusted Bash scripts before each command. Use `--no-env-script` to skip all such scripts, including automatically configured ones. The child still inherits the current environment.

## Capture an interactive shell with record

```bash
termcap record -g 80x24 session.cast
```

Run commands in the new shell. Type `exit` or press Ctrl+D to finish. To record just one program, use `termcap record -c 'python3 --version' version.cast`.

`-g` sets the terminal columns and rows during capture. Increase the column count before recording if lines wrap too soon. Increase the row count if output scrolls off the screen too quickly.

## Export animations and still frames

```bash
termcap render lesson.cast tutorial.svg --trim -t window_frame -m 17 -M 2000 -D 1200
termcap render lesson.cast tutorial.gif --trim --speed 1.5
termcap svg2gif tutorial.svg from-svg.gif --loop 0
termcap render lesson.cast frames --still-frames
```

- `--trim` checks every frame and removes unused space on the right and bottom. All frames share one viewport that includes the cursor, wide glyphs and colored backgrounds. The CAST and line wrapping stay unchanged. Use this option only for CAST to animated SVG or GIF export. With `exec` or `demo`, include `--render` or `--media-output`.
- `-m` merges rapid updates, `-M` caps long pauses and `-D` controls how long the final frame stays visible. All three take milliseconds. With `-D 0`, the last frame still gets one minimum frame interval.
- GIF export requires Chrome. Selenium may download a matching ChromeDriver on the first run. For offline use, put a compatible `chromedriver` on `PATH` in advance. Use `--loop 0` for infinite playback. `--fps` controls sampling for SVGs without discrete keyframes.
- `--still-frames` writes individual SVG files into the given directory. Run `termcap template list` for available templates and `termcap config show` for the current settings.

Run `termcap --tree` for the command tree or `termcap demo --help` for options on a specific command. See also the [template manual](termcap-templates.md).
