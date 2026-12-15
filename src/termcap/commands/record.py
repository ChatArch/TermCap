from pathlib import Path

import click

from termcap.commands.common import get_default_settings
from termcap.commands.exec_command import run_recording, split_command


def register_record_command(main):
    @main.command()
    @click.argument("output_path", required=False, type=click.Path(dir_okay=False, path_type=Path))
    @click.option("-c", "--command", help="Program to record (default: $SHELL)")
    @click.option("-g", "--geometry", help="Terminal geometry (WIDTHxHEIGHT)")
    @click.pass_context
    def record(ctx, output_path, command, geometry):
        """Record an interactive shell or a single program as a CAST file."""
        if command is None:
            command = get_default_settings()["command"]
            click.echo('Recording started. Use "exit" or Control-D to end.', err=True)
        run_recording(
            ctx, [split_command(command)], cast_output=output_path, geometry=geometry, no_env_script=True
        )
