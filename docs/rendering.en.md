# Capture and Rendering

TermCap separates terminal media processing into PTY capture, terminal-state reconstruction, and media export. Each layer has a stable data contract that can be validated and reused independently.

<div class="grid cards" markdown>

-   **Capture**

    PTY output → asciicast v2 `.cast`

-   **Render**

    CAST events → `pyte.Screen` → SVG frames

-   **Export**

    SVG timeline → deterministic Chrome sampling → GIF

</div>

## PTY → CAST

`termcap record` starts a child process with `pty.fork()`, applies terminal geometry, and writes output events as asciicast v2:

```json
{"version": 2, "width": 80, "height": 20}
[0.15, "o", "hello\r\n"]
```

The recorder:

- uses an incremental UTF-8 decoder so multibyte characters survive chunk boundaries;
- preserves ANSI control sequences, colors, and cursor movement;
- stops polling stdin after EOF while continuing to read the PTY;
- drains the PTY through EOF/EIO after the child exits so final output is not lost;
- returns the child exit code to `termcap exec`, so wrapper capture does not hide command failures.

`termcap exec` reuses the same capture layer but makes command execution the primary entry point:

```bash
termcap exec --media-output demo.svg -- python demo.py
```

It runs the original command, writes `.cast`, optionally renders SVG/GIF, and returns the original exit code. Use `demo` for independent steps and playback pauses, or `exec -- bash scripts/workflow.sh` to share shell state.

The default environment before execution can be managed by ChatEnv: `TERMCAP_EXEC_ENV_SCRIPTS` is the list of scripts to source (`:`-separated on POSIX). When nothing is configured explicitly, TermCap also tries the ChatArch convention entry `$CHATARCH_HOME/config/termcap/exec-env.sh` and `exec-env.d/*.sh`.

## CAST → SVG { #cast-to-svg }

```bash
termcap render demo.cast demo.svg
```

Events are fed into `pyte.Stream`, and terminal screen buffers are stored at meaningful timestamps. Generated SVGs expose a stable DOM contract:

```text
#terminal      outer SVG and final capture target
#screen        terminal viewport
#screen_view   vertically stacked discrete frames
```

Animation uses `@keyframes roll` with `steps(1,end)`, preventing interpolated half-frames between terminal states.

### Timing controls

- `--min-duration` merges excessively dense output updates;
- `--max-duration` caps long idle gaps;
- `--loop-delay` controls how long the final frame remains before looping.

## CAST → GIF { #cast-to-gif }

```bash
termcap render demo.cast demo.gif --format gif
```

TermCap renders an intermediate SVG in a temporary directory and sends it through the same SVG→GIF backend. The intermediate file is not written into the repository.

## SVG → GIF { #svg-to-gif }

```bash
termcap svg2gif demo.svg demo.gif
```

For TermCap/termtosvg-style SVGs, the converter:

1. opens the SVG as a standalone document using its full outer dimensions and a device scale factor of 1,
2. checks the viewport, SVG bounds and origin, then waits for fonts,
3. samples the midpoint of each discrete keyframe interval and waits for two animation frames,
4. captures the entire viewport, including the title bar, last terminal row and border, and
5. verifies the captured size and opacity of the solid terminal area before writing GIF frames in 10 ms units.

Generic SVGs without recognizable discrete keyframes fall back to uniform `--fps` sampling.

## Avoid clipping and blank space

### Bottom or right edge is clipped

Use `termcap svg2gif demo.svg demo.gif` to match the original SVG. For example, a 96×20 session with the `window_frame` theme has a 768×340 terminal inside an 815×421 window. The GIF keeps all 815×421 pixels. If the screenshot is the wrong size, has unexpected transparent regions in a solid terminal or shows a white strip at the bottom, TermCap reads the same paused viewport again. Invalid dimensions or missing opacity after the retry stop the export. A white theme is valid.

### Large blank area inside the terminal

This belongs to the recorded terminal geometry rather than browser padding. Use a compact geometry for short demos:

```bash
termcap record short.cast -g 80x12 -c "python demo.py"
```

For short tutorials, run `termcap render demo.cast demo.gif --trim`. This keeps the union of all displayed cells including early output, cursor and colored backgrounds. It preserves original wrapping and scroll positions. Omit the flag to keep the full viewport. Trimming requires a CAST and an animated SVG or GIF target.

### Black frames or shifted fonts

The converter waits for fonts and two RAF ticks rather than relying only on fixed sleeps. A screenshot smaller than the target size is rejected immediately.

## Acceptance checklist

Cover at least:

- short commands and interactive shells;
- ANSI colors and cursor movement;
- CJK/wide characters;
- carriage-return line updates;
- CAST→SVG, CAST→GIF, and SVG→GIF;
- GIF dimensions equal to the SVG viewBox and total frame duration close to the SVG timeline.

## Dimensions and timing

Relative SVG sizes use the viewBox. HiDPI displays also render at 1×. Setting `-D 0` still shows the final frame. GIF has a 10 ms time unit. Set `-M 0` on re-export to keep pauses longer than the default three-second idle limit.
