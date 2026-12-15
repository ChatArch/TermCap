"""Core recording logic."""
import codecs
import errno
import os
import pty
import select
import termios
import time
from typing import Generator, List, Union

from termcap.parser.asciicast import AsciiCastV2Header, AsciiCastV2Event
from termcap.recorder.terminal import set_terminal_size


def status_to_exit_code(status: int) -> int:
    """Convert an os.waitpid status into a shell-style exit code."""
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def _write_all(fd: int, data: bytes):
    pending = memoryview(data)
    while pending:
        pending = pending[os.write(fd, pending):]


def _read_input(input_fd: int, master_fd: int) -> tuple[bytes, bool]:
    """Forward input and signal EOF without closing the PTY's output side."""
    data = os.read(input_fd, 1024)
    if data and os.isatty(input_fd):
        return data, True

    # Record what the child prints, without echoing redirected input too.
    attrs = termios.tcgetattr(master_fd)
    if attrs[3] & termios.ECHO:
        attrs[3] &= ~termios.ECHO
        termios.tcsetattr(master_fd, termios.TCSANOW, attrs)
    if data:
        return data, True

    # A PTY has no half-close. In canonical mode the first VEOF flushes a
    # partial line, the second ends a reader such as cat. Don't inject bytes
    # into raw applications or record the synthetic keystrokes on macOS.
    if not attrs[3] & termios.ICANON:
        return b"", False
    return attrs[6][termios.VEOF] * 2, False


def record_session(
    process_args: List[str],
    columns: int,
    lines: int,
    input_fileno: int,
    output_fileno: int,
) -> Generator[Union[AsciiCastV2Header, AsciiCastV2Event], None, int]:
    """Yield a CAST header and output events, returning the child exit code."""
    if not process_args or not process_args[0]:
        raise ValueError("Missing command")
    if not (1 <= columns <= 65535 and 1 <= lines <= 65535):
        raise ValueError("Terminal dimensions must be in the range 1..65535")

    yield AsciiCastV2Header(
        version=2,
        width=columns,
        height=lines,
        timestamp=int(time.time()),
    )

    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    start_time = time.monotonic()
    pid, master_fd = pty.fork()
    if pid == 0:
        try:
            # Setting dimensions in the parent races tools that query the
            # terminal at startup. Also fix inherited shell size overrides.
            set_terminal_size(0, (columns, lines))
            for key, value in (("COLUMNS", columns), ("LINES", lines)):
                if key in os.environ:
                    os.environ[key] = str(value)
            os.execvp(process_args[0], process_args)
        except OSError as exc:
            message = f"termcap: failed to exec {process_args[0]!r}: {exc.strerror}\n"
            try:
                os.write(2, message.encode("utf-8", errors="replace"))
            finally:
                os._exit(127 if exc.errno == errno.ENOENT else 126)

    stdin_open = True
    pending = b""
    child_status = None
    try:
        # A child may write a full screen before consuming any stdin. Limit
        # queued input and keep draining output even when it isn't reading.
        os.set_blocking(master_fd, False)
        while True:
            read_fds = [master_fd]
            if stdin_open and not pending:
                read_fds.append(input_fileno)
            ready, writable, _ = select.select(read_fds, [master_fd] if pending else [], [])

            if master_fd in ready:
                try:
                    data = os.read(master_fd, 4096)
                except BlockingIOError:
                    continue
                except OSError as exc:
                    if exc.errno == errno.EIO:  # Linux signals PTY EOF with EIO.
                        break
                    raise
                if not data:
                    break

                elapsed = time.monotonic() - start_time
                _write_all(output_fileno, data)
                decoded = decoder.decode(data)
                if decoded:
                    yield AsciiCastV2Event(time=elapsed, event_type="o", event_data=decoded)

            try:
                if input_fileno in ready:
                    pending, stdin_open = _read_input(input_fileno, master_fd)
                if writable:
                    pending = pending[os.write(master_fd, pending):]
            except BlockingIOError:
                continue
            except (OSError, termios.error) as exc:
                if exc.args[0] != errno.EIO:
                    raise
                # The slave closed while forwarding input. Drain its output.
                stdin_open = False
                pending = b""

        # Only wait after EOF. A short-lived child may leave many unread bytes.
    finally:
        os.close(master_fd)
        try:
            _, child_status = os.waitpid(pid, 0)
        except ChildProcessError:
            pass

    remaining = decoder.decode(b"", final=True)
    if remaining:
        yield AsciiCastV2Event(
            time=time.monotonic() - start_time,
            event_type="o",
            event_data=remaining,
        )

    return status_to_exit_code(child_status) if child_status is not None else 0
