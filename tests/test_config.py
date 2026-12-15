import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path
from termcap.commands.config import _parse_config_value
from termcap.config.manager import ConfigManager, DEFAULT_CONFIG

@pytest.fixture
def mock_config_paths(tmp_path):
    # Use tmp_path for config file and templates dir
    config_file = tmp_path / "config.toml"
    templates_dir = tmp_path / "templates"
    
    with patch('termcap.config.manager.get_config_file') as mock_file, \
         patch('termcap.config.manager.get_templates_dir') as mock_dir:
        mock_file.return_value = config_file
        mock_dir.return_value = templates_dir
        yield mock_file, mock_dir

@pytest.fixture(autouse=True)
def reset_singleton():
    """Reset ConfigManager singleton before each test"""
    # Reset singleton state if it exists (though implementation doesn't expose reset)
    # Since ConfigManager is not a strict singleton (it's just a global variable),
    # we can just re-instantiate or ensure tests don't rely on global state.
    # However, the implementation has:
    # _config_manager = None
    # def get_config_manager(): ...
    
    # We should reset _config_manager in the module
    import termcap.config.manager
    termcap.config.manager._config_manager = None

def test_load_default_config(mock_config_paths):
    mock_file, _ = mock_config_paths
    # File doesn't exist initially
    
    manager = ConfigManager()
    config = manager.load_config()
    
    assert config == DEFAULT_CONFIG
    assert mock_file.return_value.exists()

def test_load_existing_config(mock_config_paths):
    mock_file, _ = mock_config_paths
    
    # Create existing config
    mock_content = """
    [general]
    default_template = "custom"
    """
    mock_file.return_value.parent.mkdir(parents=True, exist_ok=True)
    mock_file.return_value.write_text(mock_content, encoding='utf-8')
    
    manager = ConfigManager()
    config = manager.load_config()
    
    assert config['general']['default_template'] == "custom"
    # Ensure defaults are merged
    assert 'default_geometry' in config['general']
    assert config['general']['default_geometry'] == DEFAULT_CONFIG['general']['default_geometry']

def test_get_setting(mock_config_paths):
    manager = ConfigManager()
    value = manager.get_setting('general', 'default_template')
    assert value == 'gjm8'
    
    default_val = manager.get_setting('nonexistent', 'key', 'default')
    assert default_val == 'default'

def test_set_setting(mock_config_paths):
    manager = ConfigManager()
    manager.set_setting('general', 'default_template', 'new_template')
    
    # Reload to verify persistence
    manager = ConfigManager() # New instance to force reload
    manager._config = None
    config = manager.load_config()
    assert config['general']['default_template'] == 'new_template'

def test_available_templates(mock_config_paths):
    mock_file, mock_dir = mock_config_paths
    mock_dir.return_value.mkdir(parents=True, exist_ok=True)
    
    # Create custom template file
    (mock_dir.return_value / "my_custom.svg").touch()
    
    manager = ConfigManager()
    templates = manager.get_available_templates()
    
    assert "gjm8" in templates
    assert "my_custom" in templates
    assert templates["gjm8"] is None  # Builtin
    assert templates["my_custom"] == mock_dir.return_value / "my_custom.svg"  # Custom


def test_builtin_template_is_packaged_without_docs_fallback(mock_config_paths, tmp_path, monkeypatch):
    missing_docs = tmp_path / "missing-docs-examples"
    monkeypatch.setattr(
        ConfigManager,
        "_get_dev_template_path",
        lambda self: missing_docs,
    )

    manager = ConfigManager()

    content = manager._get_builtin_template_content("gjm8")
    assert content is not None
    assert b'id="terminal"' in content


def test_config_set_parses_toml_arrays():
    assert _parse_config_value('["a.sh", "b.sh"]') == ["a.sh", "b.sh"]


def test_chatenv_provider_registers_termcap_schema():
    from termcap.chatenv_config import TermCapConfig

    assert TermCapConfig.get_storage_name() == "TermCap"
    assert "termcap" in TermCapConfig._aliases
    assert "TERMCAP_EXEC_ENV_SCRIPTS" in TermCapConfig.get_fields()


def test_chatarch_home_respects_isolation_and_imports_legacy_settings_once(monkeypatch, tmp_path):
    from termcap.config import paths

    old = tmp_path / "legacy"
    (old / "templates").mkdir(parents=True)
    (old / "templates" / "custom.svg").write_text("<svg/>")
    (old / "config.toml").write_text("[general]")
    monkeypatch.setattr(paths, "_legacy_dir", lambda: old)
    monkeypatch.setenv("CHATARCH_HOME", str(tmp_path / "isolated"))
    assert paths.get_config_dir() == tmp_path / "isolated/config/termcap"
    assert not paths.get_config_file().exists()
    assert not (paths.get_templates_dir() / "custom.svg").exists()

    monkeypatch.delenv("CHATARCH_HOME")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert paths.get_config_file().read_text() == "[general]"
    assert (paths.get_templates_dir() / "custom.svg").read_text() == "<svg/>"
    paths.get_config_file().write_text("[exec]")
    assert paths.get_config_file().read_text() == "[exec]"
    assert (old / "config.toml").read_text() == "[general]"
