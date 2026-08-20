"""ChatEnv provider for TermCap."""

from chatenv import BaseEnvConfig, EnvField


class TermCapConfig(BaseEnvConfig):
    """Typed ChatArch env profile for TermCap."""

    _title = "TermCap Configuration"
    _aliases = ["termcap", "term-cap", "teamcap", "team-capture"]
    _storage_dir = "TermCap"

    TERMCAP_EXEC_ENV_SCRIPTS = EnvField(
        "TERMCAP_EXEC_ENV_SCRIPTS",
        default="",
        desc=(
            "Shell scripts to source before `termcap exec` runs the target command; "
            "separate multiple paths with ':' on POSIX."
        ),
    )
    TERMCAP_EXEC_ENV_SCRIPT = EnvField(
        "TERMCAP_EXEC_ENV_SCRIPT",
        default="",
        desc="Legacy single shell script to source before `termcap exec`.",
    )
    TERMCAP_EXEC_AUTO_CHATARCH_ENV = EnvField(
        "TERMCAP_EXEC_AUTO_CHATARCH_ENV",
        default="true",
        desc=(
            "Whether `termcap exec` auto-sources "
            "$CHATARCH_HOME/config/termcap/exec-env.sh and exec-env.d/*.sh."
        ),
    )

    @classmethod
    def test(cls):
        print(f"Testing {cls._title}...")
        print("TermCap ChatEnv schema is available.")
