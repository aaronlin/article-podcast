from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict


APP_ROOT = Path(__file__).resolve().parents[1]


class SetupError(RuntimeError):
    """Raised when credentials or configuration are missing."""


def load_dotenv() -> None:
    for path in (APP_ROOT / ".env", APP_ROOT / ".env.local"):
        if path.exists():
            _load_env_file(path)


def _load_env_file(path: Path) -> None:
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = _clean_env_value(value.strip())
        if key and key not in os.environ:
            os.environ[key] = value


def _clean_env_value(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def resolve_app_path(value: str | Path) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return APP_ROOT / path


def load_yaml(path: str | Path) -> Dict[str, Any]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError:
        loaded = _load_simple_yaml(text)
    else:
        loaded = yaml.safe_load(text) or {}
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected mapping in {path}")
    return loaded


def load_settings() -> Dict[str, Any]:
    settings = load_yaml(APP_ROOT / "config" / "settings.yaml")
    local_path = APP_ROOT / "config" / "settings.local.yaml"
    if local_path.exists():
        settings = _deep_merge(settings, _normalize_settings(load_yaml(local_path)))
    return _normalize_settings(settings)


def _normalize_settings(settings: Dict[str, Any]) -> Dict[str, Any]:
    podcast = settings.get("podcast")
    if isinstance(podcast, dict) and "icloud_dir" in podcast and "output_dir" not in podcast:
        normalized_podcast = dict(podcast)
        normalized_podcast["output_dir"] = normalized_podcast.pop("icloud_dir")
        settings = dict(settings)
        settings["podcast"] = normalized_podcast
    return settings


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _load_simple_yaml(text: str) -> Dict[str, Any]:
    """Parse the small settings.yaml shape when PyYAML is not installed yet."""
    root: Dict[str, Any] = {}
    current_section: Dict[str, Any] | None = None
    for raw_line in text.splitlines():
        line_without_comment = raw_line.split("#", 1)[0].rstrip()
        if not line_without_comment.strip():
            continue
        if not raw_line.startswith(" "):
            key, value = _split_yaml_pair(line_without_comment)
            if value == "":
                current_section = {}
                root[key] = current_section
            else:
                root[key] = _parse_scalar(value)
                current_section = None
            continue
        if current_section is None:
            raise ValueError("Simple YAML parser only supports one level of nested mappings.")
        key, value = _split_yaml_pair(line_without_comment.strip())
        current_section[key] = _parse_scalar(value)
    return root


def _split_yaml_pair(line: str) -> tuple[str, str]:
    if ":" not in line:
        raise ValueError(f"Expected key/value pair in settings line: {line}")
    key, value = line.split(":", 1)
    return key.strip(), value.strip()


def _parse_scalar(value: str) -> Any:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    try:
        return int(value)
    except ValueError:
        return value
