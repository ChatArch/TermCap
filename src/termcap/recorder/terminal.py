"""Terminal state management."""
import fcntl
import os
import struct
import termios
import tty
from typing import Tuple


class TerminalMode:
    """Restore the caller's input mode without undoing user window resizes."""

    def __init__(self, fd: int):
        self.fd = fd
        self.original_attrs = None

    def __enter__(self):
        try:
            self.original_attrs = termios.tcgetattr(self.fd)
        except termios.error:
            return self  # Non-terminal input, e.g. a pipe.
        tty.setraw(self.fd, termios.TCSANOW)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.original_attrs:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.original_attrs)


def get_terminal_size(fd: int) -> Tuple[int, int]:
    """Return usable (columns, rows) even for pipes or uninitialized PTYs."""
    try:
        columns, rows = os.get_terminal_size(fd)
    except OSError:
        return 80, 24
    return columns or 80, rows or 24


def set_terminal_size(fd: int, size: Tuple[int, int]):
    """Set the full struct winsize on the child terminal."""
    cols, rows = size
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
