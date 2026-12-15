import click
import toml

from termcap.cli_config import list_templates, reset_config, show_config
from termcap.config import get_config_manager


def _parse_config_value(value):
    raw = value.strip()
    if raw.startswith("[") or raw.startswith("{"):
        try:
            return toml.loads(f"value = {raw}")["value"]
        except toml.TomlDecodeError:
            pass
    if value.isdigit():
        return int(value)
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    return value


def register_config_commands(main):
    @main.group()
    def config():
        """Manage recording and rendering defaults."""

    @config.command("show")
    def config_show():
        """Print the active configuration."""
        show_config()

    @config.command("templates")
    def config_templates():
        """List available templates."""
        list_templates()

    @config.command("reset")
    def config_reset():
        """Restore defaults after confirmation."""
        if click.confirm("Are you sure you want to reset configuration to defaults?"):
            reset_config()

    @config.command("set")
    @click.argument("section")
    @click.argument("key")
    @click.argument("value")
    def config_set(section, key, value):
        """Save one configuration value."""
        manager = get_config_manager()
        value = _parse_config_value(value)
        manager.set_setting(section, key, value)
        click.echo(f"Set {section}.{key} = {value}")

    @config.command("get")
    @click.argument("section")
    @click.argument("key")
    def config_get(section, key):
        """Read one configuration value."""
        manager = get_config_manager()
        value = manager.get_setting(section, key)
        if value is not None:
            click.echo(f"{section}.{key} = {value}")
        else:
            click.echo(f"Configuration key {section}.{key} not found")
