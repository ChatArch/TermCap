import os
import pty
import sys
import termios
from unittest.mock import patch

import pytest

from termcap.recorder import core, terminal


def test_get_terminal_size_falls_back_to_nonzero_dimensions():
    with patch("os.get_terminal_size", return_value=(0, 0)):
        assert terminal.get_terminal_size(0) == (80, 24)
    with open(os.devnull, "rb") as stream:
        assert terminal.get_terminal_size(stream.fileno()) == (80, 24)


def test_terminal_mode_restores_attributes_and_preserves_user_resizes():
    master, slave = pty.openpty()
    try:
        original = termios.tcgetattr(slave)
        terminal.set_terminal_size(slave, (80, 24))
        with terminal.TerminalMode(slave):
            assert not termios.tcgetattr(slave)[3] & termios.ICANON
            terminal.set_terminal_size(slave, (122, 42))
        assert terminal.get_terminal_size(slave) == (122, 42)
        # The macOS kernel can mark PENDIN when canonical mode is restored.
        restored = termios.tcgetattr(slave)
        restored[3] &= ~getattr(termios, "PENDIN", 0)
        assert restored == original
    finally:
        os.close(master)
        os.close(slave)


@pytest.mark.parametrize("width, height", [(0, 10), (80, -1), (65536, 8)])
def test_invalid_dimensions_rejected_before_fork(width, height):
    with patch("pty.fork") as fork, pytest.raises(ValueError):
        next(core.record_session(["bash"], width, height, 0, 1))
    fork.assert_not_called()


def _record(tmp_path, command, stdin=b""):
    input_read, input_write = os.pipe()
    with os.fdopen(input_read, "rb") as source, (tmp_path / "display").open("w+b") as display:
        with os.fdopen(input_write, "wb") as pipe:
            pipe.write(stdin)
        records = core.record_session(command, 91, 13, source.fileno(), display.fileno())
        header = next(records)
        assert (header.version, header.width, header.height) == (2, 91, 13)
        events = []
        while True:
            try:
                events.append(next(records))
            except StopIteration as stop:
                exit_code = stop.value
                break

        times = [record.time for record in events]
        assert times == sorted(times)
        payload = "".join(record.event_data for record in events)
        display.seek(0)
        assert payload == display.read().decode("utf-8", errors="replace")
        return payload, exit_code


def test_record_session_size_and_exit_code(tmp_path, monkeypatch):
    monkeypatch.setenv("COLUMNS", "240")
    monkeypatch.setenv("LINES", "70")
    code = (
        "import os, shutil; "
        "assert all(os.isatty(fd) for fd in range(3)); "
        "assert os.get_terminal_size() == shutil.get_terminal_size() == (91, 13); "
        "os.write(1, b'output'); os.write(2, b'error'); raise SystemExit(7)"
    )
    assert _record(tmp_path, [sys.executable, "-c", code]) == ("outputerror", 7)


@pytest.mark.parametrize("stdin", [b"", b"line\n", b"partial"])
def test_record_session_delivers_pipe_eof_and_drains_output(tmp_path, stdin):
    code = (
        "import signal, sys; signal.alarm(4); "
        "line = sys.stdin.read(); print('read:', line.strip(), end='!')"
    )
    assert _record(tmp_path, [sys.executable, "-c", code], stdin) == (
        "read: " + stdin.decode().strip() + "!", 0
    )


def test_record_session_drains_large_final_output_and_handles_short_writes(tmp_path, monkeypatch):
    write = os.write
    monkeypatch.setattr(os, "write", lambda fd, data: write(fd, data[:123]))
    code = "import sys; sys.stdout.buffer.write('中'.encode() * 16000 + b'END\\xf0')"
    payload, status = _record(tmp_path, [sys.executable, "-c", code])
    assert status == 0
    assert payload == "中" * 16000 + "END\ufffd"


def test_record_session_preserves_signal_and_missing_command_exit_codes(tmp_path):
    assert _record(tmp_path, ["/bin/sh", "-c", "kill -TERM $$"])[1] == 143
    output, status = _record(tmp_path, ["/nonexistent/termcap-command"])
    assert "failed to exec" in output
    assert status == 127


def test_interactive_capture_only_records_terminal_echo(tmp_path):
    master, slave = pty.openpty()
    code = (
        "import getpass, signal; signal.alarm(5); "
        "name = input('Name? '); answer = getpass.getpass('Hidden? '); "
        "print('accepted' if (name, answer) == ('demo', 'private') else 'bad input')"
    )
    payload = ""
    try:
        with terminal.TerminalMode(slave), (tmp_path / "display").open("wb") as display:
            records = core.record_session(
                [sys.executable, "-c", code], 91, 13, slave, display.fileno()
            )
            next(records)
            for event in records:
                payload += event.event_data
                if payload.endswith("Name? "):
                    os.write(master, b"demo\n")
                elif payload.endswith("Hidden? "):
                    os.write(master, b"private\n")
    finally:
        os.close(master)
        os.close(slave)

    assert "demo" in payload
    assert "accepted" in payload
    assert "private" not in payload
