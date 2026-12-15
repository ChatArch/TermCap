from click.testing import CliRunner

from termcap.cli import main
from termcap.parser.asciicast import AsciiCastV2Event, AsciiCastV2Header


def test_root_command_without_subcommand_prints_help():
    result = CliRunner().invoke(main, [])
    assert result.exit_code == 0
    assert "Commands:" in result.output
    assert "exec" in result.output
    assert "record" in result.output
    assert "render" in result.output


def test_svg2gif_help_exposes_stable_conversion_options():
    result = CliRunner().invoke(main, ["svg2gif", "--help"])
    assert result.exit_code == 0
    assert "--speed" in result.output
    assert "--fps" in result.output
    assert "--loop" in result.output


def test_render_help_only_advertises_implemented_formats():
    result = CliRunner().invoke(main, ["render", "--help"])
    assert result.exit_code == 0
    assert "--format [svg|gif]" in result.output
    assert "svg|gif|cast" not in result.output


def test_exec_help_exposes_env_script_options():
    result = CliRunner().invoke(main, ["exec", "--help"])
    assert result.exit_code == 0
    assert "--env-script" in result.output
    assert "--no-env-script" in result.output


def test_svg2gif_wraps_backend_errors(monkeypatch, tmp_path):
    source = tmp_path / "input.svg"
    source.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")

    def fail(*args, **kwargs):
        raise LookupError("browser backend unavailable")

    monkeypatch.setattr("termcap.commands.svg2gif.convert_svg_to_gif", fail)
    result = CliRunner().invoke(main, ["svg2gif", str(source)])

    assert result.exit_code != 0
    assert "browser backend unavailable" in result.output
    assert "Traceback" not in result.output


def test_render_wraps_backend_errors(monkeypatch, tmp_path):
    source = tmp_path / "input.cast"
    source.write_text('{"version": 2, "width": 80, "height": 24}\n', encoding="utf-8")

    def fail(*args, **kwargs):
        raise LookupError("browser backend unavailable")

    monkeypatch.setattr("termcap.commands.render.convert_cast_to_gif", fail)
    result = CliRunner().invoke(
        main,
        ["render", str(source), "--format", "gif"],
    )

    assert result.exit_code != 0
    assert "browser backend unavailable" in result.output
    assert "Traceback" not in result.output


def test_replay_empty_cast_exits_nonzero(tmp_path):
    source = tmp_path / "empty.cast"
    source.write_text("", encoding="utf-8")

    result = CliRunner().invoke(main, ["replay", str(source)])

    assert result.exit_code != 0
    assert "Empty file" in result.output


def test_exec_writes_cast_and_propagates_exit_code(monkeypatch, tmp_path):
    cast_path = tmp_path / "hello.cast"

    def fake_record_session(*args, **kwargs):
        yield AsciiCastV2Header(version=2, width=80, height=12, timestamp=0)
        yield AsciiCastV2Event(time=0.1, event_type="o", event_data="hello from exec")
        return 7

    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_record_session)
    result = CliRunner().invoke(
        main,
        [
            "exec",
            "--no-env-script",
            "-g",
            "80x12",
            "-o",
            str(cast_path),
            "--",
            "python",
            "-c",
            "print('hello')",
        ],
    )

    assert result.exit_code == 7
    assert cast_path.exists()
    assert "hello from exec" in cast_path.read_text(encoding="utf-8")
    assert "exit code: 7" in result.output


def test_exec_sources_chatarch_default_env_scripts(monkeypatch, tmp_path):
    cast_path = tmp_path / "hello.cast"
    chatarch_home = tmp_path / "chatarch"
    env_dir = chatarch_home / "config" / "termcap"
    snippets = env_dir / "exec-env.d"
    snippets.mkdir(parents=True)
    entry = env_dir / "exec-env.sh"
    first = snippets / "10-first.sh"
    second = snippets / "20-second.sh"
    for path in (entry, first, second):
        path.write_text("export TERMCAP_TEST=1\n", encoding="utf-8")

    class FakeManager:
        def get_setting(self, section, key, default=None):
            return default

    captured = {}

    def fake_record_session(process_args, *args, **kwargs):
        captured["process_args"] = process_args
        yield AsciiCastV2Header(version=2, width=80, height=12, timestamp=0)
        return 0

    monkeypatch.setenv("CHATARCH_HOME", str(chatarch_home))
    monkeypatch.setattr("termcap.commands.exec_command.get_config_manager", lambda: FakeManager())
    monkeypatch.setattr("termcap.commands.exec_command._load_chatenv_values", lambda: {})
    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_record_session)

    result = CliRunner().invoke(
        main,
        ["exec", "-g", "80x12", "-o", str(cast_path), "--", "python", "-c", "print('hello')"],
    )

    assert result.exit_code == 0
    process_args = captured["process_args"]
    assert process_args[:5] == ["bash", "-lc", process_args[2], "termcap-exec-env", "3"]
    assert process_args[5:8] == [str(entry), str(first), str(second)]
    assert process_args[8:] == ["python", "-c", "print('hello')"]
    assert "source" in result.output


def test_exec_uses_chatenv_env_scripts(monkeypatch, tmp_path):
    cast_path = tmp_path / "hello.cast"
    script = tmp_path / "chatenv-env.sh"
    script.write_text("export TERMCAP_FROM_CHATENV=1\n", encoding="utf-8")
    captured = {}

    def fake_record_session(process_args, *args, **kwargs):
        captured["process_args"] = process_args
        yield AsciiCastV2Header(version=2, width=80, height=12, timestamp=0)
        return 0

    monkeypatch.setattr("termcap.commands.exec_command._load_chatenv_values", lambda: {
        "TERMCAP_EXEC_ENV_SCRIPTS": str(script),
    })
    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_record_session)

    result = CliRunner().invoke(
        main,
        ["exec", "-g", "80x12", "-o", str(cast_path), "--", "python", "-c", "print('hello')"],
    )

    assert result.exit_code == 0
    assert str(script) in captured["process_args"]


def test_exec_can_render_svg_after_recording(monkeypatch, tmp_path):
    cast_path = tmp_path / "hello.cast"
    svg_path = tmp_path / "hello.svg"

    def fake_record_session(*args, **kwargs):
        yield AsciiCastV2Header(version=2, width=80, height=12, timestamp=0)
        yield AsciiCastV2Event(time=0.1, event_type="o", event_data="hello")
        return 0

    def fake_render_animation(records, header, output_path, *args):
        list(records)
        assert header.width == 80
        with open(output_path, "w", encoding="utf-8") as svg_file:
            svg_file.write("<svg xmlns='http://www.w3.org/2000/svg'/>")

    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_record_session)
    monkeypatch.setattr("termcap.commands.exec_command.render_animation", fake_render_animation)

    result = CliRunner().invoke(
        main,
        [
            "exec",
            "--no-env-script",
            "-g",
            "80x12",
            "-o",
            str(cast_path),
            "--media-output",
            str(svg_path),
            "--",
            "python",
            "-c",
            "print('hello')",
        ],
    )

    assert result.exit_code == 0
    assert cast_path.exists()
    assert svg_path.exists()
    assert "Media saved" in result.output


def test_real_trees_include_tutorial_and_wrapper():
    full = CliRunner().invoke(main, ["--tree"])
    brief = CliRunner().invoke(main, ["--tree-brief"])
    assert full.exit_code == brief.exit_code == 0
    for result in (full, brief):
        assert result.output.startswith("termcap\n")
        for command in ("demo", "exec", "record", "render", "replay", "svg2gif"):
            assert f"── {command} " in result.output
    for option in ("--show-command", "--trim", "--pause"):
        assert option in full.output
        assert option not in brief.output


def test_demo_writes_one_timeline_quoting_arguments_and_stops_at_failure(tmp_path, monkeypatch):
    from termcap.parser.asciicast import read_records

    def fake_session(args, *rest):
        calls.append(args)
        yield AsciiCastV2Header(version=2, width=60, height=10)
        yield AsciiCastV2Event(0.1, "o", "no newline")
        return 7 if args[0] == "stop" else 0

    calls = []
    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_session)
    target = tmp_path / "subdir" / "demo.cast"
    result = CliRunner().invoke(main, [
        "demo", "--no-env-script", "-o", str(target), "--pause", "0.5",
        "-c", "first 'two words' '$VAR'", "-c", "stop --help", "-c", "skipped",
    ])
    assert result.exit_code == 7
    assert calls == [["first", "two words", "$VAR"], ["stop", "--help"]]
    header, first, output, second, final = read_records(str(target))
    assert header.width == 60
    assert first.time == 0 and "$ first 'two words' '$VAR'" in first.event_data
    assert output.time == 0.6
    assert second.time >= output.time + 0.5
    assert second.event_data.startswith("\r\n") and "$ stop --help" in second.event_data
    assert final.time >= second.time + 0.5 and final.event_data == "no newline"
    assert target.stat().st_mode & 0o077 == 0


def test_demo_preflights_all_commands_before_starting(tmp_path):
    target = tmp_path / "demo.cast"
    for tail in (["-c", " "], ["-c", "unclosed '"], ["--pause", "nan"], ["--trim"]):
        result = CliRunner().invoke(main, ["demo", "-o", str(target), "-c", "true", *tail])
        assert result.exit_code == 2
        assert not target.exists()


def test_exec_forwards_child_flags_and_only_displays_arguments_on_request(tmp_path, monkeypatch):
    from termcap.parser.asciicast import read_records

    args = ["example", "--help", "--render", "literal", "-o", "foo bar"]

    def fake_session(command, *rest):
        assert command == args
        yield AsciiCastV2Header(version=2, width=80, height=24)
        yield AsciiCastV2Event(0.01, "o", "child output")

    monkeypatch.setattr("termcap.commands.exec_command.record_session", fake_session)
    for flags in ([], ["--show-command", "--"]):
        target = tmp_path / "example.cast"
        result = CliRunner().invoke(main, ["exec", "--no-env-script", "-o", str(target), *flags, *args])
        assert result.exit_code == 0
        header, *events = read_records(str(target))
        assert header.command is None
        assert events[-1].event_data == "child output"
        if flags:
            assert "$ example --help --render literal -o 'foo bar'" in events[0].event_data
        else:
            assert len(events) == 1 and "foo bar" not in target.read_text()


def test_media_cannot_overwrite_raw_recording(tmp_path):
    source = tmp_path / "saved.cast"
    source.write_text("keep me")
    for args in (
        ["exec", "-o", str(source), "--render", "gif", "--media-output", str(source), "--", "true"],
        ["render", str(source), str(source)],
        ["svg2gif", str(source), str(source)],
    ):
        result = CliRunner().invoke(main, args)
        assert result.exit_code == 2 and "must be different" in result.output
        assert source.read_text() == "keep me"


def test_record_and_exec_propagate_child_errors_even_if_rendering_fails(monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise RuntimeError("No browser")

    monkeypatch.setattr("termcap.commands.exec_command.convert_cast_to_gif", fail)
    target = tmp_path / "bad.cast"
    for args in (
        ["record", str(target), "-c", "sh -c 'echo end; exit 7'"],
        ["exec", "--no-env-script", "-o", str(target), "--render", "gif", "--",
         "sh", "-c", "echo end; exit 7"],
    ):
        result = CliRunner().invoke(main, args)
        assert result.exit_code == 7
        assert "end" in target.read_text()
    assert "No browser" in result.output


def test_demo_trim_preserves_original_pty_geometry(tmp_path):
    from xml.etree import ElementTree
    from termcap.parser.asciicast import read_records

    target = tmp_path / "size.cast"
    result = CliRunner().invoke(main, [
        "demo", "-g", "80x25", "--no-env-script", "-o", str(target), "-t", "gjm8",
        "--render", "svg", "--trim", "-c", "stty size", "-c", "echo done",
    ])
    assert result.exit_code == 0, result.output
    header, *events = read_records(str(target))
    assert (header.width, header.height) == (80, 25)
    assert "25 80" in "".join(event.event_data for event in events)
    svg = ElementTree.parse(target.with_suffix(".svg")).getroot()
    assert svg.attrib["viewBox"] == "0 0 88 87"  # 11 columns, 5 rows including the cursor


def test_demo_pause_longer_than_default_idle_limit(tmp_path):
    from termcap.gif_converter import parse_animation_duration_ms
    target = tmp_path / "lesson.cast"
    result = CliRunner().invoke(main, [
        "demo", "--no-env-script", "-o", str(target), "-c", "echo A", "-c", "echo B",
        "--pause", "5", "--render", "svg",
    ])
    assert result.exit_code == 0
    assert parse_animation_duration_ms(target.with_suffix(".svg").read_text()) >= 16000
