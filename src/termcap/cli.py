"""Click-based CLI for TermCap."""
import click
from chatstyle import add_tree_option

from termcap import __version__
from termcap.commands import register_commands


@click.group(name="termcap", invoke_without_command=True)
@click.version_option(__version__, prog_name="termcap", message="%(prog)s %(version)s")
@add_tree_option(renderer_options={"root_name": "termcap"})
@click.pass_context
def main(ctx):
    """Record terminal sessions and CLI tutorials as CAST, SVG or GIF."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


register_commands(main)


if __name__ == "__main__":
    main()
