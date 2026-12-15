"""Command wrapper that records a process while it runs."""
import os
import shlex
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import click

from termcap.commands.common import ensure_distinct_paths, get_default_settings, trim_option
from termcap.config import get_config_manager
from termcap.config.paths import chatarch_home
from termcap.gif_converter import convert_cast_to_gif
from termcap.parser.asciicast import AsciiCastV2Event, read_records
from termcap.recorder.core import record_session
from termcap.recorder.terminal import TerminalMode, get_terminal_size
from termcap.renderer import render_animation


@contextmanager
def _stream_fileno(stream, fallback_mode):
    try:
        fd = stream.fileno()
    except (AttributeError, OSError):
        with open(os.devnull, fallback_mode) as fallback:
            yield fallback.fileno()
    else:
        yield fd


def _parse_geometry(geometry, output_fd):
    if geometry is None:
        return get_terminal_size(output_fd)
    try:
        columns, lines = map(int, geometry.split("x"))
    except ValueError as exc:
        raise click.UsageError(f"Invalid geometry '{geometry}'. Use format like '80x24'") from exc
    if not (1 <= columns <= 65535 and 1 <= lines <= 65535):
        raise click.UsageError("Geometry must use WIDTHxHEIGHT values in 1..65535")
    return columns, lines


def split_command(command):
    try:
        args = shlex.split(command)
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc
    if not args or not args[0]:
        raise click.UsageError("Missing command")
    return args


def _session_events(commands, env_scripts, show_command, pause, columns, lines, input_fd, output_fd):
    """Concatenate PTYs into one CAST. Reading pauses only affect playback."""
    offset = 0.0
    new_line = True
    for index, args in enumerate(commands):
        command = _wrap_command_with_env_scripts(args, env_scripts)
        records = record_session(command, columns, lines, input_fd, output_fd)
        header = next(records)
        if index == 0:
            yield header
        if show_command:
            label = shlex.join(args)
            # Display control characters literally, never as terminal commands.
            label = "".join(c if c.isprintable() else ascii(c)[1:-1] for c in label)
            prompt = ("" if new_line else "\r\n") + f"\x1b[36m$ {label}\x1b[0m\r\n"
            yield AsciiCastV2Event(offset, "o", prompt)
            offset += pause
            new_line = True

        started = time.monotonic()
        last = 0.0
        while True:
            try:
                event = next(records)
            except StopIteration as stop:
                code = stop.value or 0
                break
            last = event.time
            new_line = event.event_data.endswith("\n")
            yield event._replace(time=offset + last)
        if code:
            return code
        offset += max(last, time.monotonic() - started) + pause
    return 0


def _write_recording(records, output_path):
    count = 0
    exit_code = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # A recording can contain private terminal output.
    with open(output_path, "w", encoding="utf-8", buffering=1,
              opener=lambda path, flags: os.open(path, flags, 0o600)) as cast_file:
        while True:
            try:
                record_item = next(records)
            except StopIteration as stop:
                exit_code = stop.value if stop.value is not None else 0
                break
            print(record_item.to_json_line(), file=cast_file)
            if hasattr(record_item, "event_type"):
                count += 1
    return count, exit_code


def _infer_render_format(render_format, media_output):
    if render_format:
        return render_format
    if media_output is None:
        return None
    suffix = media_output.suffix.lower()
    if suffix in {".svg", ".gif"}:
        return suffix[1:]
    raise click.UsageError("--media-output needs .svg or .gif, or pass --render explicitly")


def _chatarch_exec_env_scripts():
    env_dir = chatarch_home() / "config" / "termcap"
    scripts = []
    entry_script = env_dir / "exec-env.sh"
    if entry_script.is_file():
        scripts.append(entry_script)
    snippets_dir = env_dir / "exec-env.d"
    if snippets_dir.is_dir():
        scripts.extend(sorted(path for path in snippets_dir.glob("*.sh") if path.is_file()))
    return scripts


def _split_script_value(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        raw_values = value
    else:
        raw = str(value).strip()
        if not raw:
            return []
        raw_values = raw.split(os.pathsep)
    return [Path(str(item).strip()).expanduser() for item in raw_values if str(item).strip()]


def _bool_value(value, default=True):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off"}


def _load_chatenv_values():
    try:
        from chatenv import get_paths
        from termcap.chatenv_config import TermCapConfig
    except Exception:
        return {}

    try:
        env_file = TermCapConfig.get_active_env_file(get_paths().envs_dir)
        return TermCapConfig._read_env_values(env_file)
    except Exception:
        return {}


def _require_scripts_exist(scripts, label):
    resolved = []
    for script in scripts:
        if not script.is_file():
            raise click.UsageError(f"{label} not found: {script}")
        resolved.append(script)
    return resolved


def _resolve_env_scripts(cli_env_scripts, no_env_script):
    if no_env_script:
        return []

    explicit_scripts = _split_script_value(cli_env_scripts)
    if explicit_scripts:
        return _require_scripts_exist(explicit_scripts, "Environment script")

    env_scripts = []
    env_scripts.extend(_split_script_value(os.environ.get("TERMCAP_EXEC_ENV_SCRIPTS")))
    env_scripts.extend(_split_script_value(os.environ.get("TERMCAP_EXEC_ENV_SCRIPT")))
    if env_scripts:
        return _require_scripts_exist(env_scripts, "Configured environment script")

    chatenv_values = _load_chatenv_values()
    chatenv_scripts = []
    chatenv_scripts.extend(_split_script_value(chatenv_values.get("TERMCAP_EXEC_ENV_SCRIPTS")))
    chatenv_scripts.extend(_split_script_value(chatenv_values.get("TERMCAP_EXEC_ENV_SCRIPT")))
    if chatenv_scripts:
        return _require_scripts_exist(chatenv_scripts, "ChatEnv TermCap env script")

    manager = get_config_manager()
    configured_scripts = []
    configured_scripts.extend(
        _split_script_value(manager.get_setting("exec", "default_env_scripts", []))
    )
    configured_scripts.extend(
        _split_script_value(manager.get_setting("exec", "default_env_script", ""))
    )
    if configured_scripts:
        return _require_scripts_exist(configured_scripts, "Configured exec env script")

    auto_chatarch_env = manager.get_setting("exec", "auto_chatarch_env", True)
    auto_chatarch_env = chatenv_values.get("TERMCAP_EXEC_AUTO_CHATARCH_ENV", auto_chatarch_env)
    auto_chatarch_env = os.environ.get("TERMCAP_EXEC_AUTO_CHATARCH_ENV", auto_chatarch_env)
    if _bool_value(auto_chatarch_env, default=True):
        return _chatarch_exec_env_scripts()

    return []


def _wrap_command_with_env_scripts(command, env_scripts):
    if not env_scripts:
        return command
    return [
        "bash",
        "-lc",
        (
            'count="$1"; shift; set -a; '
            'for p in "${@:1:$count}"; do source "$p"; done; '
            'set +a; shift "$count"; exec "$@"'
        ),
        "termcap-exec-env",
        str(len(env_scripts)),
        *[str(script) for script in env_scripts],
        *command,
    ]


def _render_media(cast_output, render_format, output_path, template, trim, pause):
    if render_format is None:
        return None

    defaults = get_default_settings()
    template = template or defaults["template"]
    min_duration = defaults["min_duration"]
    max_duration = defaults["max_duration"]
    loop_delay = defaults["loop_delay"]

    if max_duration and pause:
        max_duration = max(max_duration, round(pause * 1000))

    # Check again now both names can resolve to the same file on macOS.
    ensure_distinct_paths(cast_output, output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if render_format == "svg":
        records_iter = read_records(str(cast_output))
        try:
            header = next(records_iter)
        except StopIteration as exc:
            raise click.ClickException("Empty recording; cannot render SVG") from exc
        render_animation(
            records_iter,
            header,
            str(output_path),
            template,
            min_duration,
            max_duration,
            loop_delay,
            trim,
        )
        return output_path

    convert_cast_to_gif(
        cast_output,
        output_path,
        template_name=template,
        min_duration=min_duration,
        max_duration=max_duration,
        loop_delay=loop_delay,
        trim=trim,
    )
    return output_path


def run_recording(
    ctx, commands, *, cast_output, geometry, show_command=False, pause=0.8,
    render_format=None, media_output=None, template=None, trim=False, env_scripts=(), no_env_script=False,
):
    """Run validated commands, keep the raw recording even if rendering fails."""
    if cast_output is None:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        cast_output = Path(f"termcap_{stamp}_{time.time_ns() % 1_000_000_000:09d}.cast")

    cast_output = cast_output.expanduser()
    render_format = _infer_render_format(render_format, media_output)
    if trim and not render_format:
        raise click.UsageError("--trim requires --render or --media-output")
    if render_format:
        media_output = media_output.expanduser() if media_output else cast_output.with_suffix(f".{render_format}")
        ensure_distinct_paths(cast_output, media_output)
    scripts = _resolve_env_scripts(env_scripts, no_env_script)
    for script in scripts:
        click.echo(f"source {script}", err=True)

    start_time = time.monotonic()
    try:
        with _stream_fileno(sys.stdin, "rb") as input_fd, _stream_fileno(sys.stdout, "wb") as output_fd:
            columns, lines = _parse_geometry(geometry, output_fd)
            with TerminalMode(input_fd):
                records = _session_events(
                    commands, scripts, show_command, pause, columns, lines, input_fd, output_fd
                )
                count, exit_code = _write_recording(records, cast_output)
    except OSError as exc:
        raise click.ClickException(str(exc)) from exc

    duration = time.monotonic() - start_time
    click.echo(f"Recording saved: {cast_output}", err=True)
    click.echo(f"Duration: {duration:.1f}s, events: {count}, exit code: {exit_code}", err=True)
    try:
        media_path = _render_media(
            cast_output, render_format, media_output, template, trim, pause if show_command else 0
        )
    except Exception as exc:
        click.echo(f"Error rendering media: {exc}", err=True)
        ctx.exit(exit_code or 1)
    if media_path:
        click.echo(f"Media saved: {media_path}", err=True)
    ctx.exit(exit_code)


def _capture_options(func):
    options = [
        click.option("-o", "--output", "cast_output", type=click.Path(dir_okay=False, path_type=Path),
                     help="CAST output path"),
        click.option("-g", "--geometry", help="Terminal geometry (WIDTHxHEIGHT)"),
        click.option("--render", "render_format", type=click.Choice(["svg", "gif"]),
                     help="Render the recording after the command exits"),
        click.option("--media-output", type=click.Path(dir_okay=False, path_type=Path),
                     help="Rendered SVG/GIF output path; suffix can infer --render"),
        click.option("--env-script", "env_scripts", multiple=True,
                     type=click.Path(dir_okay=False, path_type=Path),
                     help="Shell script to source before each command; repeatable"),
        click.option("--no-env-script", is_flag=True, help="Disable all environment scripts"),
        trim_option,
        click.option("-t", "--template", help="SVG template to use when rendering"),
    ]
    for option in reversed(options):
        func = option(func)
    return func


def register_exec_command(main):
    @main.command("exec", context_settings={"allow_interspersed_args": False})
    @click.argument("command_args", nargs=-1, type=click.UNPROCESSED, required=True)
    @_capture_options
    @click.option("--show-command", is_flag=True, help="Include the command and its arguments in the recording")
    @click.pass_context
    def exec_command(ctx, command_args, **options):
        """Run a command and save its terminal output. Use -- before the command."""
        if not command_args[0]:
            raise click.UsageError("Missing command. Use: termcap exec -- <command>")
        run_recording(ctx, [list(command_args)], **options)

    @main.command("demo")
    @click.option("-c", "--command", "steps", multiple=True, required=True,
                  help="One command with shell-style quoting per step. Repeat for more steps.")
    @_capture_options
    @click.option("--pause", type=click.FloatRange(0, 60), default=0.8, show_default=True,
                  help="Seconds to read commands and results during playback")
    @click.pass_context
    def demo(ctx, steps, pause, **options):
        """Record commands and their output as one tutorial. Stop on the first failure.

        Each step starts a separate process. No shell expansion is performed.
        Commands and arguments are visible in the recording. Avoid secrets.
        """
        if not 0 <= pause <= 60:
            raise click.UsageError("--pause must be between 0 and 60 seconds")
        commands = [split_command(step) for step in steps]
        run_recording(ctx, commands, show_command=True, pause=pause, **options)
