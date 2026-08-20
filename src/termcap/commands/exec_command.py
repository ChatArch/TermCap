"""Command wrapper that records a process while it runs."""
import io
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel

from termcap.commands.common import get_default_settings
from termcap.config import get_config_manager
from termcap.gif_converter import convert_cast_to_gif
from termcap.parser.asciicast import read_records
from termcap.recorder.core import record_session
from termcap.recorder.terminal import TerminalMode, get_terminal_size
from termcap.renderer import render_animation


@contextmanager
def _stream_fileno(stream, fallback_mode):
    try:
        yield stream.fileno()
        return
    except (AttributeError, OSError, io.UnsupportedOperation):
        pass

    with open(os.devnull, fallback_mode) as fallback:
        yield fallback.fileno()


def _parse_geometry(geometry):
    if not geometry:
        try:
            return get_terminal_size(sys.stdout.fileno())
        except (AttributeError, OSError, io.UnsupportedOperation):
            return 80, 24
    try:
        columns, lines = map(int, geometry.split("x"))
    except ValueError as exc:
        raise click.UsageError(f"Invalid geometry '{geometry}'. Use format like '80x24'") from exc
    if columns <= 0 or lines <= 0:
        raise click.UsageError("Geometry must use positive WIDTHxHEIGHT values")
    return columns, lines


def _write_recording(records, output_path):
    count = 0
    exit_code = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as cast_file:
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


def _chatarch_exec_env_dir():
    chatarch_home = Path(os.environ.get("CHATARCH_HOME") or "~/.chatarch").expanduser()
    return chatarch_home / "config" / "termcap"


def _chatarch_exec_env_scripts():
    env_dir = _chatarch_exec_env_dir()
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


def _render_media(cast_output, render_format, media_output, template):
    if render_format is None:
        return None

    defaults = get_default_settings()
    template = template or defaults["template"]
    min_duration = defaults["min_duration"]
    max_duration = defaults["max_duration"]
    loop_delay = defaults["loop_delay"]

    output_path = media_output or cast_output.with_suffix(f".{render_format}")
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
        )
        return output_path

    convert_cast_to_gif(
        cast_output,
        output_path,
        template_name=template,
        min_duration=min_duration,
        max_duration=max_duration,
        loop_delay=loop_delay,
    )
    return output_path


def register_exec_command(main):
    @main.command(
        "exec",
        context_settings={"ignore_unknown_options": True, "allow_extra_args": True},
    )
    @click.argument("command_args", nargs=-1, type=click.UNPROCESSED, required=True)
    @click.option("-o", "--output", "cast_output", type=click.Path(path_type=Path), help="CAST output path")
    @click.option("-g", "--geometry", help="Terminal geometry (WIDTHxHEIGHT)")
    @click.option(
        "--render",
        "render_format",
        type=click.Choice(["svg", "gif"]),
        help="Render the recording after the command exits",
    )
    @click.option(
        "--media-output",
        type=click.Path(path_type=Path),
        help="Rendered SVG/GIF output path; suffix can infer --render",
    )
    @click.option(
        "--env-script",
        "env_scripts",
        multiple=True,
        type=click.Path(dir_okay=False, path_type=Path),
        help="Shell script to source before running the command; repeatable",
    )
    @click.option(
        "--no-env-script",
        is_flag=True,
        help="Disable ChatEnv, environment, config, and ChatArch default env scripts",
    )
    @click.option("-t", "--template", help="SVG template to use when rendering")
    @click.pass_context
    def exec_command(
        ctx,
        command_args,
        cast_output,
        geometry,
        render_format,
        media_output,
        env_scripts,
        no_env_script,
        template,
    ):
        """Execute a command while saving a terminal recording."""
        command = list(command_args)
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            raise click.UsageError("Missing command. Use: termcap exec -- <command>")

        if cast_output is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            cast_output = Path(f"termcap_{timestamp}.cast")

        render_format = _infer_render_format(render_format, media_output)
        env_scripts = _resolve_env_scripts(env_scripts, no_env_script)
        command = _wrap_command_with_env_scripts(command, env_scripts)
        columns, lines = _parse_geometry(geometry)
        console = Console()
        console.print(
            Panel(
                "Running command and recording the PTY session.",
                title="TermCap Exec",
                border_style="green",
            )
        )
        for script in env_scripts:
            console.print(f"[cyan]•[/cyan] source {script}")

        start_time = time.time()
        with _stream_fileno(sys.stdin, "rb") as input_fd, _stream_fileno(sys.stdout, "wb") as output_fd:
            with TerminalMode(input_fd):
                records = record_session(command, columns, lines, input_fd, output_fd)
                count, exit_code = _write_recording(records, cast_output)

        duration = time.time() - start_time
        console.print(f"[bold green]✓ Recording saved[/bold green]: {cast_output}")
        console.print(f"Duration: {duration:.1f}s, events: {count}, exit code: {exit_code}")

        try:
            media_path = _render_media(cast_output, render_format, media_output, template)
        except click.ClickException:
            raise
        except Exception as exc:
            raise click.ClickException(str(exc)) from exc
        if media_path:
            console.print(f"[bold green]✓ Media saved[/bold green]: {media_path}")

        ctx.exit(exit_code)
