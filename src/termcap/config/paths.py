"""Keep TermCap settings and templates under ChatArch home."""
import os
import shutil
from pathlib import Path

import platformdirs


def chatarch_home() -> Path:
    return Path(os.environ.get("CHATARCH_HOME") or "~/.chatarch").expanduser()


def get_config_dir() -> Path:
    path = chatarch_home() / "config" / "termcap"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_data_dir() -> Path:
    path = chatarch_home() / "data" / "termcap"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _legacy_dir() -> Path:
    return Path(platformdirs.user_config_dir("termcap", "rexwzh"))


def get_templates_dir() -> Path:
    path = get_config_dir() / "templates"
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        if not os.environ.get("CHATARCH_HOME"):
            for template in (_legacy_dir() / "templates").glob("*.svg"):
                if template.is_file() and not template.is_symlink():
                    shutil.copy2(template, path / template.name)
    return path


def get_config_file() -> Path:
    path = get_config_dir() / "config.toml"
    if not path.exists() and not os.environ.get("CHATARCH_HOME"):
        previous = _legacy_dir() / "config.toml"
        if previous.is_file() and not previous.is_symlink():
            shutil.copy2(previous, path)
    return path
