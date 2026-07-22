#!/usr/bin/env python3
"""Validate generated Calagopus Egg packages without touching a Panel."""

from __future__ import annotations

from pathlib import Path
import hashlib
import re
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SLUGS = {
    "minecraft-java",
    "velocity",
    "vialimbo",
    "youer",
    "fabric",
    "quilt",
    "forge",
    "neoforge",
    "rust",
}
STARTUP_BUILTINS = {"SERVER_MEMORY", "SERVER_PORT"}
INSTALLER_BUILTINS = {"DEBIAN_FRONTEND", "HOME"}


def verify_checksum_file(directory: Path) -> None:
    manifest = directory / "SHA256SUMS"
    if not manifest.is_file():
        raise ValueError(f"missing checksum manifest: {manifest}")
    for line in manifest.read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        target = directory / relative
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"checksum mismatch: {target}")


def validate_package(slug: str) -> None:
    directory = ROOT / slug
    yaml_path = directory / "egg.yaml"
    if not yaml_path.is_file():
        raise ValueError(f"missing package file: {yaml_path}")
    unexpected = sorted(
        path.name for path in directory.iterdir() if path.name != "egg.yaml"
    )
    if unexpected:
        raise ValueError(f"{slug}: unexpected external files: {unexpected}")

    egg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if egg["author"] != "GIGABAIT":
        raise ValueError(f"{slug}: author must be GIGABAIT")
    if not egg["startup_commands"]:
        raise ValueError(f"{slug}: startup command is required")
    commands = egg["startup_commands"]
    if len(set(commands.values())) != len(commands):
        raise ValueError(f"{slug}: duplicate startup commands")
    if any("startup.sh" in command for command in commands.values()):
        raise ValueError(f"{slug}: external startup scripts are forbidden")
    if slug in {"minecraft-java", "youer", "rust"} and len(commands) < 2:
        raise ValueError(f"{slug}: expected useful startup profiles")
    for command in commands.values():
        subprocess.run(["bash", "-n"], input=command, text=True, check=True)

    installer = egg["scripts"]["installation"]["content"]
    if not installer.startswith("#!/bin/bash\n"):
        raise ValueError(f"{slug}: embedded installer must use Bash")
    if "TensaCraft/eggs" in installer or "install.sh" in installer:
        raise ValueError(f"{slug}: embedded installer must be self-contained")
    subprocess.run(["bash", "-n"], input=installer, text=True, check=True)
    if "meta" in egg:
        raise ValueError(f"{slug}: unsupported PTDL/Pelican meta block")

    runtime_images = egg["docker_images"].values()
    if slug == "rust":
        if set(runtime_images) != {"ghcr.io/pterodactyl/games:rust"}:
            raise ValueError("rust: unexpected runtime image")
    elif any(not image.startswith("ghcr.io/pterodactyl/yolks:java_") for image in runtime_images):
        raise ValueError(f"{slug}: Java runtime images must be Pterodactyl yolks")

    variables = egg["variables"]
    env_names = [variable["env_variable"] for variable in variables]
    if len(env_names) != len(set(env_names)):
        raise ValueError(f"{slug}: duplicate environment variable")
    if any("uk" not in variable["name_translations"] for variable in variables):
        raise ValueError(f"{slug}: every variable needs a Ukrainian name")

    startup_refs = set(
        re.findall(r"\{\{([A-Z][A-Z0-9_]*)\}\}", "\n".join(commands.values()))
    )
    unknown_startup_refs = startup_refs - set(env_names) - STARTUP_BUILTINS
    if unknown_startup_refs:
        raise ValueError(
            f"{slug}: unknown startup variables: {sorted(unknown_startup_refs)}"
        )

    installer_refs = set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)", installer))
    unknown_installer_refs = installer_refs - set(env_names) - INSTALLER_BUILTINS
    if unknown_installer_refs:
        raise ValueError(
            f"{slug}: unknown installer variables: {sorted(unknown_installer_refs)}"
        )


def main() -> None:
    found_slugs = {path.parent.name for path in ROOT.glob("*/egg.yaml")}
    if found_slugs != EXPECTED_SLUGS:
        raise ValueError(
            f"unexpected package set: expected {sorted(EXPECTED_SLUGS)}, got {sorted(found_slugs)}"
        )
    for slug in sorted(EXPECTED_SLUGS):
        validate_package(slug)
    verify_checksum_file(ROOT)
    print(f"Validated {len(EXPECTED_SLUGS)} Calagopus Egg packages.")


if __name__ == "__main__":
    main()
