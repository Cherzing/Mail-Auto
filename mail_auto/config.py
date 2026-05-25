import os
import yaml
from pathlib import Path

DEFAULT_CONFIG = {
    "smtp": {
        "host": "smtp.example.com",
        "port": 465,
        "use_ssl": True,
        "use_tls": False,
        "username": "",
        "password": "",
        "sender_name": "Mail-Auto",
        "sender_email": "",
    },
    "template_dir": "templates",
    "log_dir": "logs",
    "scheduler": {
        "timezone": "Asia/Shanghai",
    },
    "retry": {
        "max_retries": 3,
        "base_delay": 5,
        "max_delay": 300,
    },
    "batch": {
        "delay_between_emails": 1.0,
    },
}


def _resolve_env_vars(value):
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        env_key = value[2:-1]
        return os.environ.get(env_key, "")
    return value


def _apply_env_vars(obj):
    if isinstance(obj, dict):
        return {k: _apply_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_apply_env_vars(v) for v in obj]
    return _resolve_env_vars(obj)


def _deep_merge(base, override):
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


class Config:
    def __init__(self, config_path=None, cli_overrides=None):
        self._data = DEFAULT_CONFIG.copy()
        if config_path and Path(config_path).exists():
            with open(config_path, "r", encoding="utf-8") as f:
                user_config = yaml.safe_load(f) or {}
            self._data = _deep_merge(self._data, user_config)
        self._data = _apply_env_vars(self._data)
        if cli_overrides:
            self._apply_cli_overrides(cli_overrides)

    def _apply_cli_overrides(self, overrides):
        for key, value in overrides.items():
            if value is None:
                continue
            keys = key.split(".")
            target = self._data
            for k in keys[:-1]:
                target = target.setdefault(k, {})
            target[keys[-1]] = value

    def get(self, key, default=None):
        keys = key.split(".")
        target = self._data
        for k in keys:
            if isinstance(target, dict) and k in target:
                target = target[k]
            else:
                return default
        return target

    @property
    def smtp(self):
        return self._data["smtp"]

    @property
    def template_dir(self):
        return self._data["template_dir"]

    @property
    def log_dir(self):
        return self._data["log_dir"]

    @property
    def retry(self):
        return self._data["retry"]

    @property
    def batch(self):
        return self._data["batch"]

    @property
    def scheduler(self):
        return self._data["scheduler"]
