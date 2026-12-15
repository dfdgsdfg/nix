#!/usr/bin/env python3
"""Merge the managed Codex defaults without replacing app-managed settings."""

from __future__ import annotations

import os
import re
import stat
import sys
import tomllib
import tempfile
from pathlib import Path


TOP_LEVEL = {
    "model": '"gpt-6.2-sol"',
    "model_context_window": "272000",
    "model_reasoning_effort": '"high"',
    "plan_mode_reasoning_effort": '"high"',
    "check_for_update_on_startup": "false",
}

REMOVE_TOP_LEVEL = ("service_tier",)

SECTIONS = {
    "agents": {
        "enabled": "true",
        "max_concurrent_threads_per_session": "6",
        "default_subagent_model": '"gpt-6-luna"',
        "default_subagent_reasoning_effort": '"high"',
    },
    "features": {
        "fast_mode": "true",
    },
}


def set_keys(block: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        pattern = re.compile(rf"(?m)^[ \t]*{re.escape(key)}[ \t]*=.*$")
        replacement = f"{key} = {value}"
        if pattern.search(block):
            block = pattern.sub(lambda _: replacement, block, count=1)
        else:
            if block and not block.endswith("\n"):
                block += "\n"
            block += replacement + "\n"
    return block


def set_top_level(text: str, values: dict[str, str]) -> str:
    section = re.search(r"(?m)^\s*\[[^\n]+\]\s*$", text)
    split_at = section.start() if section else len(text)
    return set_keys(text[:split_at], values) + text[split_at:]


def remove_top_level(text: str, keys: tuple[str, ...]) -> str:
    section = re.search(r"(?m)^\s*\[[^\n]+\]\s*$", text)
    split_at = section.start() if section else len(text)
    block = text[:split_at]
    for key in keys:
        block = re.sub(rf"(?m)^[ \t]*{re.escape(key)}[ \t]*=.*\n?", "", block)
    return block + text[split_at:]


def set_section(text: str, name: str, values: dict[str, str]) -> str:
    header = re.compile(rf"(?m)^\s*\[{re.escape(name)}\]\s*$")
    match = header.search(text)
    if match is None:
        text = text.rstrip() + f"\n\n[{name}]\n"
        return text + set_keys("", values)

    next_section = re.search(r"(?m)^\s*\[[^\n]+\]\s*$", text[match.end() :])
    end = match.end() + next_section.start() if next_section else len(text)
    return text[: match.end()] + set_keys(text[match.end() : end], values) + text[end:]


def validate(text: str) -> None:
    if not text.strip():
        return
    try:
        parsed = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SystemExit(f"config.toml is invalid TOML; refusing to overwrite: {error}") from error
    if not isinstance(parsed, dict):
        raise SystemExit("config.toml is not a TOML table; refusing to overwrite")


def migrate_model_selections(text: str) -> str:
    """Upgrade model-valued TOML keys without rewriting prompts or credentials."""
    validate(text)
    replacements = {'gpt-6.1-sol': 'gpt-6.2-sol',
                    'gpt-6-astra': 'gpt-6.3-astra', 'gpt-6.2-astra': 'gpt-6.3-astra',
                    'gpt-6-sol': 'gpt-6.2-sol', 'gpt-5.6-luna': 'gpt-6-luna',
                    'gpt-5.6-sol': 'gpt-6.2-sol',
                    'gpt-5.6-terra': 'gpt-6.2-sol'}
    pattern = re.compile(
        r'(?m)^(?P<prefix>[ \t]*(?:model|default_subagent_model)[ \t]*=[ \t]*)'
        r'(?P<quote>["\'])(?P<model>(?:model/)?(?:gpt-5\.6-(?:luna|sol|terra)|gpt-6-sol|gpt-6\.1-sol|gpt-6(?:\.2)?-astra))(?P=quote)')

    def replace(match):
        # A key-looking line inside a multiline prompt is not a TOML key.
        try:
            tomllib.loads(text[:match.start()])
        except tomllib.TOMLDecodeError:
            return match.group(0)
        value = match['model']
        prefix = 'model/' if value.startswith('model/') else ''
        return match['prefix'] + match['quote'] + prefix + replacements[value[len(prefix):]] + match['quote']

    return pattern.sub(replace, text)


def migrate_deprecated_features(text: str) -> str:
    """Replace the obsolete flag, preserving explicit agents.enabled and prompts."""
    validate(text)
    parsed = tomllib.loads(text)
    features = parsed.get("features", {})
    if "multi_agent" not in features:
        return text
    enabled = features["multi_agent"]
    if not isinstance(enabled, bool):
        raise SystemExit("features.multi_agent is not boolean; refusing to overwrite")
    pattern = re.compile(r"(?m)^[ \t]*(?P<key>[^#=\n]*\bmulti_agent\b[^#=\n]*)=.*(?:\n|$)")
    for match in pattern.finditer(text):
        prefix = text[:match.start()]
        try:
            before = tomllib.loads(prefix)
            probe = tomllib.loads(prefix + match["key"] + "= true\n")
        except tomllib.TOMLDecodeError:
            # A key-looking line inside a multiline prompt is not an assignment.
            continue
        if ("multi_agent" not in before.get("features", {})
                and probe.get("features", {}).get("multi_agent") is True):
            updated = text[:match.start()] + text[match.end():]
            break
    else:
        raise SystemExit("cannot safely remove features.multi_agent; refusing to overwrite")
    if "enabled" not in parsed.get("agents", {}):
        updated = set_section(updated, "agents", {"enabled": str(enabled).lower()})
    validate(updated)
    return updated


def merge(text: str) -> str:
    validate(text)
    text = migrate_model_selections(text)
    text = migrate_deprecated_features(text)
    text = remove_top_level(text, REMOVE_TOP_LEVEL)
    text = set_top_level(text, TOP_LEVEL)
    for section, values in SECTIONS.items():
        text = set_section(text, section, values)
    text = text.rstrip() + "\n"
    validate(text)
    return text


def update_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    original = path.read_text() if path.exists() else ""
    updated = merge(original)
    if updated == original:
        return

    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as temporary:
            temporary.write(updated)
        os.chmod(temporary_name, mode)
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main() -> None:
    if len(sys.argv) == 1:
        sys.stdout.write(merge(sys.stdin.read()))
    elif len(sys.argv) == 2:
        update_file(Path(sys.argv[1]).expanduser())
    else:
        raise SystemExit(f"usage: {sys.argv[0]} [CONFIG_PATH]")


if __name__ == "__main__":
    main()
