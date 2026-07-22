#!/usr/bin/env python3
"""Build native Calagopus 1.1.0 Egg YAML exports.

The exported files are intentionally self-contained. Installation scripts only
use official project APIs and official Pterodactyl runtime/installer images.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
import hashlib
import uuid

import yaml


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT
AUTHOR = "GIGABAIT"
NAMESPACE = uuid.UUID("e0841d21-7810-4cbc-89e8-42a50fd95a68")

EXISTING_UUIDS = {
    "minecraft-java": "95bd7f2d-d536-4bd1-b346-0c58c14795a5",
    "velocity": "73c0d9ee-667d-472a-80bb-8cd12912e5aa",
    "vialimbo": "15658392-66f2-43c0-9756-58ad51416d7b",
    "youer": "4d6d93bf-0857-485a-b482-ff149a43e3f9",
    "rust": "898b7385-7f2b-4812-8f3b-41b6d6223b4c",
}


class Literal(str):
    """String that PyYAML should emit as a literal block."""


class EggDumper(yaml.SafeDumper):
    pass


EggDumper.add_representer(
    Literal,
    lambda dumper, data: dumper.represent_scalar(
        "tag:yaml.org,2002:str", str(data), style="|"
    ),
)


@dataclass(frozen=True)
class Variable:
    name: str
    uk_name: str
    description: str
    uk_description: str
    env: str
    default: str
    rules: tuple[str, ...]
    editable: bool = True
    viewable: bool = True
    secret: bool = False

    def export(self, order: int) -> dict[str, Any]:
        return {
            "name": self.name,
            "name_translations": {"uk": self.uk_name},
            "description": self.description,
            "description_translations": {"uk": self.uk_description},
            "order": order,
            "env_variable": self.env,
            "default_value": self.default,
            "user_viewable": self.viewable,
            "user_editable": self.editable,
            "secret": self.secret,
            "rules": list(self.rules),
        }


@dataclass(frozen=True)
class Egg:
    slug: str
    name: str
    description: str
    files: dict[str, dict[str, Any]]
    done: tuple[str, ...]
    stop: str
    installation_container: str
    installation_entrypoint: str
    installation_script: str
    startup_commands: dict[str, str]
    docker_images: dict[str, str]
    variables: tuple[Variable, ...]
    features: tuple[str, ...] = ()
    force_outgoing_ip: bool = False
    separate_port: bool = False

    @property
    def egg_uuid(self) -> str:
        return EXISTING_UUIDS.get(
            self.slug, str(uuid.uuid5(NAMESPACE, f"uk.gigabait.egg.{self.slug}"))
        )

    def export(self) -> dict[str, Any]:
        return {
            "uuid": self.egg_uuid,
            "name": self.name,
            "description": self.description,
            "author": AUTHOR,
            "config": {
                "files": self.files,
                "startup": {"done": list(self.done), "strip_ansi": False},
                "stop": {"type": "command", "value": self.stop},
            },
            "scripts": {
                "installation": {
                    "container": self.installation_container,
                    "entrypoint": self.installation_entrypoint,
                    "content": Literal(self.installation_script.strip() + "\n"),
                }
            },
            "startup_commands": self.startup_commands,
            "force_outgoing_ip": self.force_outgoing_ip,
            "separate_port": self.separate_port,
            "features": list(self.features),
            "docker_images": self.docker_images,
            "file_denylist": [],
            "variables": [variable.export(index) for index, variable in enumerate(self.variables)],
        }


def var(
    name: str,
    uk_name: str,
    description: str,
    uk_description: str,
    env: str,
    default: str,
    *rules: str,
    editable: bool = True,
    viewable: bool = True,
    secret: bool = False,
) -> Variable:
    return Variable(
        name,
        uk_name,
        description,
        uk_description,
        env,
        default,
        tuple(rules),
        editable,
        viewable,
        secret,
    )


def replace(
    match: str,
    value: Any,
    *,
    insert_new: bool = True,
    update_existing: bool = True,
    if_value: str | None = None,
) -> dict[str, Any]:
    return {
        "match": match,
        "insert_new": insert_new,
        "update_existing": update_existing,
        "if_value": if_value,
        "replace_with": value,
    }


def config_file(
    parser: str, replacements: Iterable[dict[str, Any]], *, create_new: bool = True
) -> dict[str, Any]:
    return {
        "create_new": create_new,
        "parser": parser,
        "replace": list(replacements),
    }


JAVA_IMAGES_ALL = {
    f"Java {version}": f"ghcr.io/pterodactyl/yolks:java_{version}"
    for version in (8, 11, 16, 17, 18, 19, 21, 22, 23, 24, 25)
}
JAVA_IMAGES_MODERN = {
    f"Java {version}": f"ghcr.io/pterodactyl/yolks:java_{version}"
    for version in (17, 21, 25)
}
JAVA_IMAGES_21_PLUS = {
    f"Java {version}": f"ghcr.io/pterodactyl/yolks:java_{version}"
    for version in (21, 25)
}

JAVA_DEFAULT_PREFIX = (
    "java -Xms128M -Xmx{{SERVER_MEMORY}}M -Dterminal.jline=false -Dterminal.ansi=true "
)
JAVA_AIKAR_PREFIX = (
    "java -Xms128M -Xmx{{SERVER_MEMORY}}M -XX:+UseG1GC -XX:+ParallelRefProcEnabled "
    "-XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions "
    "-XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:G1NewSizePercent=30 "
    "-XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M "
    "-XX:G1ReservePercent=20 -XX:G1HeapWastePercent=5 "
    "-XX:G1MixedGCCountTarget=4 -XX:InitiatingHeapOccupancyPercent=15 "
    "-XX:G1MixedGCLiveThresholdPercent=90 -XX:G1RSetUpdatingPauseTimePercent=5 "
    "-XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem -XX:MaxTenuringThreshold=1 "
    "-Dusing.aikars.flags=https://mcflags.emc.gs -Daikars.new.flags=true "
    "-Dterminal.jline=false -Dterminal.ansi=true "
)


def java_startup_commands(
    target: str, *, optimized: bool = True
) -> dict[str, str]:
    commands = {"Default": f"{JAVA_DEFAULT_PREFIX}{target}"}
    if optimized:
        commands["Aikar G1GC"] = f"{JAVA_AIKAR_PREFIX}{target}"
    return commands


def server_properties(*, velocity: bool = False) -> dict[str, dict[str, Any]]:
    values = [
        ("server-ip", "0.0.0.0"),
        ("server-port", "{{server.build.default.port}}"),
        ("query.port", "{{server.build.default.port}}"),
        ("motd", "{{env.MOTD}}"),
        ("max-players", "{{env.MAX_PLAYERS}}"),
        ("online-mode", "{{env.ONLINE_MODE}}"),
        ("difficulty", "{{env.DIFFICULTY}}"),
        ("gamemode", "{{env.GAMEMODE}}"),
        ("force-gamemode", "{{env.FORCE_GAMEMODE}}"),
        ("pvp", "{{env.PVP}}"),
        ("view-distance", "{{env.VIEW_DISTANCE}}"),
        ("simulation-distance", "{{env.SIMULATION_DISTANCE}}"),
        ("spawn-protection", "{{env.SPAWN_PROTECTION}}"),
        ("allow-nether", "{{env.ALLOW_NETHER}}"),
        ("enable-command-block", "{{env.ENABLE_COMMAND_BLOCK}}"),
        ("level-name", "{{env.LEVEL_NAME}}"),
        ("level-seed", "{{env.LEVEL_SEED}}"),
        ("level-type", "{{env.LEVEL_TYPE}}"),
        ("generate-structures", "{{env.GENERATE_STRUCTURES}}"),
        ("hardcore", "{{env.HARDCORE}}"),
        ("allow-flight", "{{env.ALLOW_FLIGHT}}"),
        ("white-list", "{{env.WHITE_LIST}}"),
        ("enforce-whitelist", "{{env.ENFORCE_WHITELIST}}"),
        ("player-idle-timeout", "{{env.PLAYER_IDLE_TIMEOUT}}"),
        ("max-tick-time", "{{env.MAX_TICK_TIME}}"),
        ("network-compression-threshold", "{{env.NETWORK_COMPRESSION_THRESHOLD}}"),
        ("enforce-secure-profile", "{{env.ENFORCE_SECURE_PROFILE}}"),
        ("enable-query", "{{env.ENABLE_QUERY}}"),
        ("enable-rcon", "{{env.ENABLE_RCON}}"),
        ("rcon.port", "{{env.RCON_PORT}}"),
        ("rcon.password", "{{env.RCON_PASSWORD}}"),
        ("resource-pack", "{{env.RESOURCE_PACK_URL}}"),
        ("resource-pack-sha1", "{{env.RESOURCE_PACK_SHA1}}"),
        ("require-resource-pack", "{{env.RESOURCE_PACK_REQUIRED}}"),
    ]
    files = {
        "server.properties": config_file(
            "properties", (replace(key, value) for key, value in values)
        )
    }
    if velocity:
        files["config/paper-global.yml"] = config_file(
            "yaml",
            (
                replace("proxies.velocity.enabled", "{{env.VELOCITY_ENABLED}}"),
                replace("proxies.velocity.secret", "{{env.VELOCITY_SECRET}}"),
            ),
            create_new=False,
        )
    return files


def minecraft_server_variables() -> tuple[Variable, ...]:
    return (
        var("MOTD", "Опис сервера", "Message shown in the server list.", "Текст у списку серверів.", "MOTD", "A Minecraft Server", "required", "string", "max:255"),
        var("Maximum Players", "Максимум гравців", "Maximum simultaneous players.", "Максимальна кількість одночасних гравців.", "MAX_PLAYERS", "20", "required", "integer", "min:1", "max:1000"),
        var("Online Mode", "Онлайн-режим", "Authenticate players with Mojang services.", "Перевіряти гравців через сервіси Mojang.", "ONLINE_MODE", "true", "required", "boolean"),
        var("Difficulty", "Складність", "World difficulty.", "Складність світу.", "DIFFICULTY", "normal", "required", "string", "in:peaceful,easy,normal,hard"),
        var("Game Mode", "Режим гри", "Default game mode.", "Стандартний режим гри.", "GAMEMODE", "survival", "required", "string", "in:survival,creative,adventure,spectator"),
        var("Force Game Mode", "Примусовий режим гри", "Force the default game mode when players join.", "Примусово застосовувати стандартний режим при вході.", "FORCE_GAMEMODE", "false", "required", "boolean"),
        var("PVP", "PVP", "Allow player-versus-player combat.", "Дозволити бої між гравцями.", "PVP", "true", "required", "boolean"),
        var("View Distance", "Дальність огляду", "Chunk view distance.", "Дальність огляду в чанках.", "VIEW_DISTANCE", "10", "required", "integer", "min:2", "max:32"),
        var("Simulation Distance", "Дальність симуляції", "Chunk simulation distance.", "Дальність симуляції в чанках.", "SIMULATION_DISTANCE", "10", "required", "integer", "min:2", "max:32"),
        var("Spawn Protection", "Захист спавну", "Spawn protection radius in blocks.", "Радіус захисту спавну в блоках.", "SPAWN_PROTECTION", "16", "required", "integer", "min:0", "max:100"),
        var("Allow Nether", "Дозволити Незер", "Enable the Nether dimension.", "Увімкнути вимір Незеру.", "ALLOW_NETHER", "true", "required", "boolean"),
        var("Command Blocks", "Командні блоки", "Enable command blocks.", "Увімкнути командні блоки.", "ENABLE_COMMAND_BLOCK", "false", "required", "boolean"),
        var("Level Name", "Назва світу", "World directory name.", "Назва каталогу світу.", "LEVEL_NAME", "world", "required", "string", "regex:/^[A-Za-z0-9._-]+$/", "max:64"),
        var("Level Seed", "Seed світу", "Optional world generation seed.", "Необов'язковий seed генерації світу.", "LEVEL_SEED", "", "nullable", "string", "max:128"),
        var("Level Type", "Тип світу", "World generator type or preset.", "Тип або preset генератора світу.", "LEVEL_TYPE", "minecraft:normal", "required", "string", "max:128"),
        var("Generate Structures", "Генерувати структури", "Generate villages and other structures.", "Генерувати села та інші структури.", "GENERATE_STRUCTURES", "true", "required", "boolean"),
        var("Hardcore", "Хардкор", "Enable hardcore mode.", "Увімкнути хардкорний режим.", "HARDCORE", "false", "required", "boolean"),
        var("Allow Flight", "Дозволити політ", "Allow flight without automatic kicks.", "Дозволити політ без автоматичного відключення.", "ALLOW_FLIGHT", "false", "required", "boolean"),
        var("Whitelist", "Білий список", "Enable the player whitelist.", "Увімкнути білий список гравців.", "WHITE_LIST", "false", "required", "boolean"),
        var("Enforce Whitelist", "Примусовий білий список", "Disconnect online players removed from the whitelist.", "Відключати онлайн-гравців, видалених із білого списку.", "ENFORCE_WHITELIST", "false", "required", "boolean"),
        var("Idle Timeout", "Тайм-аут бездіяльності", "Minutes before an idle player is disconnected; 0 disables it.", "Хвилини до відключення неактивного гравця; 0 вимикає.", "PLAYER_IDLE_TIMEOUT", "0", "required", "integer", "min:0", "max:1440"),
        var("Maximum Tick Time", "Максимальний час тіку", "Watchdog threshold in milliseconds; -1 disables it.", "Поріг watchdog у мілісекундах; -1 вимикає.", "MAX_TICK_TIME", "60000", "required", "integer", "min:-1"),
        var("Compression Threshold", "Поріг стиснення", "Network packet compression threshold; -1 disables compression.", "Поріг стиснення мережевих пакетів; -1 вимикає.", "NETWORK_COMPRESSION_THRESHOLD", "256", "required", "integer", "min:-1"),
        var("Secure Profiles", "Захищені профілі", "Require Mojang-signed player public keys.", "Вимагати підписані Mojang публічні ключі гравців.", "ENFORCE_SECURE_PROFILE", "true", "required", "boolean"),
        var("Query", "Query", "Enable the GameSpy query listener on the primary port.", "Увімкнути GameSpy query на основному порту.", "ENABLE_QUERY", "false", "required", "boolean"),
        var("RCON", "RCON", "Enable remote console access.", "Увімкнути віддалений доступ до консолі.", "ENABLE_RCON", "false", "required", "boolean"),
        var("RCON Port", "Порт RCON", "Allocated RCON port.", "Виділений порт RCON.", "RCON_PORT", "25575", "required", "integer", "min:1", "max:65535"),
        var("RCON Password", "Пароль RCON", "Password used when RCON is enabled.", "Пароль для увімкненого RCON.", "RCON_PASSWORD", "change-me-now", "required", "string", "min:8", "max:64", secret=True),
        var("Resource Pack URL", "URL ресурспаку", "Optional direct resource-pack download URL.", "Необов'язковий прямий URL ресурспаку.", "RESOURCE_PACK_URL", "", "nullable", "url"),
        var("Resource Pack SHA-1", "SHA-1 ресурспаку", "Optional lowercase SHA-1 checksum for the resource pack.", "Необов'язкова SHA-1 сума ресурспаку малими літерами.", "RESOURCE_PACK_SHA1", "", "nullable", "string", "regex:/^$|^[a-f0-9]{40}$/"),
        var("Require Resource Pack", "Вимагати ресурспак", "Require clients to accept the resource pack.", "Вимагати від клієнтів прийняти ресурспак.", "RESOURCE_PACK_REQUIRED", "false", "required", "boolean"),
    )


PAPER_INSTALL = r'''#!/bin/bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends jq ca-certificates
rm -rf /var/lib/apt/lists/*
cd /mnt/server
project="$(printf '%s' "${CORE_TYPE}" | tr '[:upper:]' '[:lower:]')"
case "${project}" in
  paper|folia)
    project_json="$(curl -fsSL "https://fill.papermc.io/v3/projects/${project}")"
    if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
      version="$(jq -r '[.versions[] | .[] | select(test("SNAPSHOT|pre|rc"; "i") | not)][0]' <<<"${project_json}")"
    else
      version="${MINECRAFT_VERSION}"
    fi
    [[ -n "${version}" && "${version}" != "null" ]] || { echo "No stable ${project} version found." >&2; exit 1; }

    if [[ "${BUILD_NUMBER}" == "latest" ]]; then
      build_url="https://fill.papermc.io/v3/projects/${project}/versions/${version}/builds/latest"
    else
      build_url="https://fill.papermc.io/v3/projects/${project}/versions/${version}/builds/${BUILD_NUMBER}"
    fi
    build_json="$(curl -fsSL "${build_url}")"
    download_url="$(jq -er '.downloads["server:default"].url' <<<"${build_json}")"
    expected_hash="$(jq -er '.downloads["server:default"].checksums.sha256' <<<"${build_json}")"
    curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "${download_url}"
    printf '%s  %s\n' "${expected_hash}" "${SERVER_JARFILE}.part" | sha256sum -c -
    ;;
  purpur)
    if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
      version="$(curl -fsSL https://api.purpurmc.org/v2/purpur | jq -er '.metadata.current')"
    else
      version="${MINECRAFT_VERSION}"
    fi
    if [[ "${BUILD_NUMBER}" == "latest" ]]; then
      build_json="$(curl -fsSL "https://api.purpurmc.org/v2/purpur/${version}/latest")"
      build="$(jq -er '.build' <<<"${build_json}")"
      expected_hash="$(jq -er '.md5' <<<"${build_json}")"
    else
      build="${BUILD_NUMBER}"
      build_json="$(curl -fsSL "https://api.purpurmc.org/v2/purpur/${version}/${build}")"
      expected_hash="$(jq -er '.md5' <<<"${build_json}")"
    fi
    curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "https://api.purpurmc.org/v2/purpur/${version}/${build}/download"
    printf '%s  %s\n' "${expected_hash}" "${SERVER_JARFILE}.part" | md5sum -c -
    ;;
  *)
    echo "CORE_TYPE must be paper, folia, or purpur." >&2
    exit 1
    ;;
esac

mv -f "${SERVER_JARFILE}.part" "${SERVER_JARFILE}"
printf '%s\n' "${project} ${version}" > .egg-version
echo "Installed ${project} ${version}."
'''


def paper_egg() -> Egg:
    variables = (
        var("Server Core", "Ядро сервера", "Server implementation to install.", "Реалізація сервера для встановлення.", "CORE_TYPE", "paper", "required", "string", "in:paper,folia,purpur"),
        var("Minecraft Version", "Версія Minecraft", "Exact Minecraft version or latest stable.", "Точна версія Minecraft або latest для стабільної.", "MINECRAFT_VERSION", "latest", "required", "string", "max:32"),
        var("Build", "Збірка", "Exact provider build or latest.", "Точний номер збірки або latest.", "BUILD_NUMBER", "latest", "required", "string", "max:32"),
        var("Server Jar", "Файл сервера", "Installed server jar filename.", "Назва встановленого jar-файлу сервера.", "SERVER_JARFILE", "server.jar", "required", "string", "regex:/^[A-Za-z0-9._-]+\\.jar$/"),
        *minecraft_server_variables(),
        var("Velocity Support", "Підтримка Velocity", "Enable modern Velocity forwarding in Paper-compatible cores.", "Увімкнути сучасний forwarding Velocity у сумісних ядрах.", "VELOCITY_ENABLED", "false", "required", "boolean"),
        var("Velocity Secret", "Секрет Velocity", "Forwarding secret shared with Velocity.", "Спільний секрет forwarding із Velocity.", "VELOCITY_SECRET", "change-me", "required", "string", "min:8", "max:256", secret=True),
    )
    return Egg(
        slug="minecraft-java",
        name="Minecraft Java",
        description="A clean Paper, Folia, or Purpur server with strict provider resolution, verified downloads, native Calagopus configuration, and official Pterodactyl Java images.",
        files=server_properties(velocity=True),
        done=(")! For help, type ",),
        stop="stop",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=PAPER_INSTALL,
        startup_commands=java_startup_commands("-jar {{SERVER_JARFILE}} nogui"),
        docker_images=JAVA_IMAGES_ALL,
        variables=variables,
        features=("eula", "java_version"),
    )


VELOCITY_INSTALL = r'''#!/bin/bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends jq ca-certificates
rm -rf /var/lib/apt/lists/*
cd /mnt/server
project_json="$(curl -fsSL https://fill.papermc.io/v3/projects/velocity)"
if [[ "${VELOCITY_VERSION}" == "latest" ]]; then
  version="$(jq -r '[.versions[] | .[] | select(test("SNAPSHOT"; "i") | not)][0]' <<<"${project_json}")"
else
  version="${VELOCITY_VERSION}"
fi
[[ -n "${version}" && "${version}" != "null" ]] || { echo "No stable Velocity version found." >&2; exit 1; }

if [[ "${VELOCITY_BUILD}" == "latest" ]]; then
  build_url="https://fill.papermc.io/v3/projects/velocity/versions/${version}/builds/latest"
else
  build_url="https://fill.papermc.io/v3/projects/velocity/versions/${version}/builds/${VELOCITY_BUILD}"
fi
build_json="$(curl -fsSL "${build_url}")"
download_url="$(jq -er '.downloads["server:default"].url' <<<"${build_json}")"
expected_hash="$(jq -er '.downloads["server:default"].checksums.sha256' <<<"${build_json}")"
curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "${download_url}"
printf '%s  %s\n' "${expected_hash}" "${SERVER_JARFILE}.part" | sha256sum -c -
mv -f "${SERVER_JARFILE}.part" "${SERVER_JARFILE}"

case "${version}" in
  4.*) config_branch="dev/4.0.0" ;;
  *) config_branch="dev/3.0.0" ;;
esac
if [[ ! -s velocity.toml ]]; then
  curl -fL --retry 3 --retry-delay 2 -o velocity.toml "https://raw.githubusercontent.com/PaperMC/Velocity/${config_branch}/proxy/src/main/resources/default-velocity.toml"
fi
printf '%s\n' "${version}" > .egg-version
echo "Installed Velocity ${version}."
'''


def velocity_egg() -> Egg:
    files = {
        "velocity.toml": config_file(
            "file",
            (
                replace("bind = ", 'bind = "0.0.0.0:{{server.build.default.port}}"', insert_new=False),
                replace("motd = ", 'motd = "{{env.MOTD}}"', insert_new=False),
                replace("show-max-players = ", "show-max-players = {{env.MAX_PLAYERS}}", insert_new=False),
                replace("online-mode = ", "online-mode = {{env.ONLINE_MODE}}", insert_new=False),
                replace("player-info-forwarding-mode = ", 'player-info-forwarding-mode = "{{env.FORWARDING_MODE}}"', insert_new=False),
                replace("forwarding-secret-file = ", 'forwarding-secret-file = "forwarding.secret"', insert_new=False),
            ),
        )
    }
    variables = (
        var("Velocity Version", "Версія Velocity", "Exact stable Velocity version or latest.", "Точна стабільна версія Velocity або latest.", "VELOCITY_VERSION", "latest", "required", "string", "max:32"),
        var("Velocity Build", "Збірка Velocity", "Exact build number or latest.", "Точний номер збірки або latest.", "VELOCITY_BUILD", "latest", "required", "string", "max:32"),
        var("Server Jar", "Файл сервера", "Installed proxy jar filename.", "Назва jar-файлу проксі.", "SERVER_JARFILE", "velocity.jar", "required", "string", "regex:/^[A-Za-z0-9._-]+\\.jar$/"),
        var("MOTD", "Опис проксі", "Message shown in the server list.", "Текст у списку серверів.", "MOTD", "A Velocity Proxy", "required", "string", "max:255"),
        var("Maximum Players", "Максимум гравців", "Player count displayed by the proxy.", "Кількість гравців, яку показує проксі.", "MAX_PLAYERS", "500", "required", "integer", "min:1", "max:100000"),
        var("Online Mode", "Онлайн-режим", "Authenticate players at the proxy.", "Перевіряти гравців на проксі.", "ONLINE_MODE", "true", "required", "boolean"),
        var("Forwarding Mode", "Режим forwarding", "Velocity player information forwarding mode.", "Режим передачі даних гравців Velocity.", "FORWARDING_MODE", "modern", "required", "string", "in:none,legacy,bungeeguard,modern"),
        var("Forwarding Secret", "Секрет forwarding", "Secret shared with backend servers.", "Секрет, спільний із backend-серверами.", "VELOCITY_SECRET", "change-me-now", "required", "string", "min:8", "max:256", secret=True),
    )
    return Egg(
        slug="velocity",
        name="Velocity",
        description="A modern Velocity proxy with verified PaperMC downloads, protected forwarding secret storage, and official Pterodactyl Java images.",
        files=files,
        done=("Done (",),
        stop="end",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=VELOCITY_INSTALL,
        startup_commands={
            "Default": "umask 077 && printf '%s\\n' \"$VELOCITY_SECRET\" > forwarding.secret && exec java -Xms128M -Xmx{{SERVER_MEMORY}}M -Dterminal.jline=false -Dterminal.ansi=true -jar {{SERVER_JARFILE}}"
        },
        docker_images=JAVA_IMAGES_MODERN,
        variables=variables,
        features=("java_version",),
    )


VIALIMBO_INSTALL = r'''#!/bin/bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends jq ca-certificates
rm -rf /var/lib/apt/lists/*
cd /mnt/server
versions_json="$(curl -fsSL -G --data-urlencode "game_versions=[\"${MINECRAFT_VERSION}\"]" https://api.modrinth.com/v2/project/limbo-server/version)"
version_json="$(jq -ec '.[0]' <<<"${versions_json}")" || { echo "No Limbo release supports Minecraft ${MINECRAFT_VERSION}." >&2; exit 1; }
download_url="$(jq -er '[.files[] | select(.primary == true)][0].url // .files[0].url' <<<"${version_json}")"
expected_hash="$(jq -er '[.files[] | select(.primary == true)][0].hashes.sha512 // .files[0].hashes.sha512' <<<"${version_json}")"
version="$(jq -er '.version_number' <<<"${version_json}")"
curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "${download_url}"
printf '%s  %s\n' "${expected_hash}" "${SERVER_JARFILE}.part" | sha512sum -c -
mv -f "${SERVER_JARFILE}.part" "${SERVER_JARFILE}"

mkdir -p plugins
if [[ "${VIALIMBO_VERSION}" == "latest" ]]; then
  job_json="$(curl -fsSL https://ci.loohpjames.com/job/ViaLimbo/lastSuccessfulBuild/api/json)"
  artifact="$(jq -er '.artifacts[0].relativePath' <<<"${job_json}")"
  plugin_url="https://ci.loohpjames.com/job/ViaLimbo/lastSuccessfulBuild/artifact/${artifact}"
  plugin_name="$(basename "${artifact}")"
else
  plugin_name="ViaLimbo-${VIALIMBO_VERSION}.jar"
  plugin_url="https://repo.loohpjames.com/repository/com/loohp/ViaLimbo/${VIALIMBO_VERSION}/${plugin_name}"
fi
curl -fL --retry 3 --retry-delay 2 -o "plugins/${plugin_name}.part" "${plugin_url}"
mv -f "plugins/${plugin_name}.part" "plugins/${plugin_name}"
printf '%s\n' "${version}" > .egg-version
echo "Installed Limbo ${version} and ViaLimbo ${VIALIMBO_VERSION}."
'''


def vialimbo_egg() -> Egg:
    files = {
        "server.properties": config_file(
            "properties",
            (
                replace("server-ip", "0.0.0.0"),
                replace("server-port", "{{server.build.default.port}}"),
                replace("velocity-modern", "{{env.VELOCITY_ENABLED}}"),
                replace("forwarding-secrets", "{{env.VELOCITY_SECRET}}"),
            ),
        )
    }
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Minecraft protocol version served by Limbo.", "Версія протоколу Minecraft для Limbo.", "MINECRAFT_VERSION", "1.21.8", "required", "string", "max:32"),
        var("ViaLimbo Version", "Версія ViaLimbo", "Exact ViaLimbo version or latest successful build.", "Точна версія ViaLimbo або latest успішна збірка.", "VIALIMBO_VERSION", "latest", "required", "string", "max:64"),
        var("Server Jar", "Файл сервера", "Installed Limbo jar filename.", "Назва jar-файлу Limbo.", "SERVER_JARFILE", "limbo.jar", "required", "string", "regex:/^[A-Za-z0-9._-]+\\.jar$/"),
        var("Velocity Support", "Підтримка Velocity", "Enable modern Velocity forwarding.", "Увімкнути сучасний forwarding Velocity.", "VELOCITY_ENABLED", "true", "required", "boolean"),
        var("Velocity Secret", "Секрет Velocity", "Forwarding secret shared with Velocity.", "Спільний секрет forwarding із Velocity.", "VELOCITY_SECRET", "change-me-now", "required", "string", "min:8", "max:256", secret=True),
    )
    return Egg(
        slug="vialimbo",
        name="ViaLimbo",
        description="A lightweight Limbo server with ViaLimbo, strict Modrinth/Jenkins downloads, checksum verification where provided, and official Pterodactyl Java images.",
        files=files,
        done=("Limbo server listening on",),
        stop="stop",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=VIALIMBO_INSTALL,
        startup_commands=java_startup_commands(
            "-jar {{SERVER_JARFILE}}", optimized=False
        ),
        docker_images=JAVA_IMAGES_MODERN,
        variables=variables,
        features=("java_version",),
    )


YOUER_INSTALL = r'''#!/bin/bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends jq ca-certificates
rm -rf /var/lib/apt/lists/*
cd /mnt/server
if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
  version="$(curl -fsSL https://api.mohistmc.com/project/youer/versions | jq -er '.[0].name')"
else
  version="${MINECRAFT_VERSION}"
fi
builds_json="$(curl -fsSL "https://api.mohistmc.com/project/youer/${version}/builds")"
if [[ "${YOUER_BUILD}" == "latest" ]]; then
  build_json="$(jq -ec '.[0]' <<<"${builds_json}")"
else
  build_json="$(jq -ec --arg build "${YOUER_BUILD}" '[.[] | select((.id | tostring) == $build)][0]' <<<"${builds_json}")"
fi
build_id="$(jq -er '.id' <<<"${build_json}")"
expected_hash="$(jq -er '.file_sha256' <<<"${build_json}")"
curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "https://api.mohistmc.com/project/youer/${version}/builds/${build_id}/download"
printf '%s  %s\n' "${expected_hash}" "${SERVER_JARFILE}.part" | sha256sum -c -
mv -f "${SERVER_JARFILE}.part" "${SERVER_JARFILE}"
printf '%s\n' "${version} build ${build_id}" > .egg-version
echo "Installed Youer ${version} build ${build_id}."
'''


def youer_egg() -> Egg:
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Exact supported Minecraft version or latest.", "Точна підтримувана версія Minecraft або latest.", "MINECRAFT_VERSION", "latest", "required", "string", "max:32"),
        var("Youer Build", "Збірка Youer", "Exact build ID or latest.", "Точний ID збірки або latest.", "YOUER_BUILD", "latest", "required", "string", "max:32"),
        var("Server Jar", "Файл сервера", "Installed Youer jar filename.", "Назва jar-файлу Youer.", "SERVER_JARFILE", "youer.jar", "required", "string", "regex:/^[A-Za-z0-9._-]+\\.jar$/"),
        *minecraft_server_variables(),
    )
    return Egg(
        slug="youer",
        name="Youer",
        description="A clean Youer hybrid server with strict MohistMC API resolution, SHA-256 verification, native Calagopus configuration, and official Pterodactyl Java images.",
        files=server_properties(),
        done=("Done (",),
        stop="stop",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=YOUER_INSTALL,
        startup_commands=java_startup_commands("-jar {{SERVER_JARFILE}} nogui"),
        docker_images=JAVA_IMAGES_21_PLUS,
        variables=variables,
        features=("eula", "java_version"),
    )


FABRIC_INSTALL = r'''#!/bin/bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends jq ca-certificates
rm -rf /var/lib/apt/lists/*
cd /mnt/server
if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
  game_version="$(curl -fsSL https://meta.fabricmc.net/v2/versions/game | jq -er '[.[] | select(.stable == true)][0].version')"
else
  game_version="${MINECRAFT_VERSION}"
fi
if [[ "${FABRIC_LOADER_VERSION}" == "latest" ]]; then
  loader_version="$(curl -fsSL https://meta.fabricmc.net/v2/versions/loader | jq -er '[.[] | select(.stable == true)][0].version')"
else
  loader_version="${FABRIC_LOADER_VERSION}"
fi
if [[ "${FABRIC_INSTALLER_VERSION}" == "latest" ]]; then
  installer_version="$(curl -fsSL https://meta.fabricmc.net/v2/versions/installer | jq -er '[.[] | select(.stable == true)][0].version')"
else
  installer_version="${FABRIC_INSTALLER_VERSION}"
fi
download_url="https://meta.fabricmc.net/v2/versions/loader/${game_version}/${loader_version}/${installer_version}/server/jar"
curl -fL --retry 3 --retry-delay 2 -o "${SERVER_JARFILE}.part" "${download_url}"
[[ -s "${SERVER_JARFILE}.part" ]] || { echo "Fabric server jar is empty." >&2; exit 1; }
mv -f "${SERVER_JARFILE}.part" "${SERVER_JARFILE}"
mkdir -p mods
printf '%s\n' "${game_version} loader ${loader_version} installer ${installer_version}" > .egg-version
echo "Installed Fabric ${game_version} with loader ${loader_version}."
'''


def fabric_egg() -> Egg:
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Exact Minecraft version or latest stable.", "Точна версія Minecraft або latest стабільна.", "MINECRAFT_VERSION", "latest", "required", "string", "max:32"),
        var("Fabric Loader", "Fabric Loader", "Exact stable loader version or latest.", "Точна стабільна версія loader або latest.", "FABRIC_LOADER_VERSION", "latest", "required", "string", "max:32"),
        var("Fabric Installer", "Fabric Installer", "Exact stable installer version or latest.", "Точна стабільна версія installer або latest.", "FABRIC_INSTALLER_VERSION", "latest", "required", "string", "max:32"),
        var("Server Jar", "Файл сервера", "Installed Fabric launcher filename.", "Назва launcher-файлу Fabric.", "SERVER_JARFILE", "fabric-server.jar", "required", "string", "regex:/^[A-Za-z0-9._-]+\\.jar$/"),
        *minecraft_server_variables(),
    )
    return Egg(
        slug="fabric",
        name="Fabric",
        description="A universal Fabric server resolved from Fabric Meta, with a self-contained launcher, native Calagopus configuration, and official Pterodactyl Java images.",
        files=server_properties(),
        done=("Done (",),
        stop="stop",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=FABRIC_INSTALL,
        startup_commands=java_startup_commands(
            "-jar {{SERVER_JARFILE}} nogui", optimized=False
        ),
        docker_images=JAVA_IMAGES_ALL,
        variables=variables,
        features=("eula", "java_version"),
    )


QUILT_INSTALL = r'''#!/bin/bash
set -euo pipefail

cd /mnt/server

if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
  game_version="$(curl -fsSL https://meta.quiltmc.org/v3/versions/game | jq -er '[.[] | select(.stable == true)][0].version')"
else
  game_version="${MINECRAFT_VERSION}"
fi
if [[ "${QUILT_LOADER_VERSION}" == "latest" ]]; then
  loader_version="$(curl -fsSL https://meta.quiltmc.org/v3/versions/loader | jq -er '[.[] | select(.version | contains("-") | not)][0].version')"
else
  loader_version="${QUILT_LOADER_VERSION}"
fi
if [[ "${QUILT_INSTALLER_VERSION}" == "latest" ]]; then
  installer_json="$(curl -fsSL https://meta.quiltmc.org/v3/versions/installer | jq -ec '.[0]')"
else
  installer_json="$(curl -fsSL https://meta.quiltmc.org/v3/versions/installer | jq -ec --arg version "${QUILT_INSTALLER_VERSION}" '[.[] | select(.version == $version)][0]')"
fi
installer_version="$(jq -er '.version' <<<"${installer_json}")"
installer_url="$(jq -er '.url' <<<"${installer_json}")"
expected_hash="$(curl -fsSL "${installer_url}.sha256")"
curl -fL --retry 3 --retry-delay 2 -o quilt-installer.jar.part "${installer_url}"
printf '%s  %s\n' "${expected_hash}" quilt-installer.jar.part | sha256sum -c -
mv -f quilt-installer.jar.part quilt-installer.jar
java -jar quilt-installer.jar install server "${game_version}" "${loader_version}" --install-dir=/mnt/server --download-server
rm -f quilt-installer.jar
[[ -s quilt-server-launch.jar ]] || { echo "Quilt launcher was not created." >&2; exit 1; }
mkdir -p mods
printf '%s\n' "${game_version} loader ${loader_version} installer ${installer_version}" > .egg-version
echo "Installed Quilt ${game_version} with loader ${loader_version}."
'''


def quilt_egg() -> Egg:
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Exact Minecraft version or latest stable.", "Точна версія Minecraft або latest стабільна.", "MINECRAFT_VERSION", "latest", "required", "string", "max:32"),
        var("Quilt Loader", "Quilt Loader", "Exact stable loader version or latest.", "Точна стабільна версія loader або latest.", "QUILT_LOADER_VERSION", "latest", "required", "string", "max:32"),
        var("Quilt Installer", "Quilt Installer", "Exact installer version or latest.", "Точна версія installer або latest.", "QUILT_INSTALLER_VERSION", "latest", "required", "string", "max:32"),
        *minecraft_server_variables(),
    )
    return Egg(
        slug="quilt",
        name="Quilt",
        description="A universal Quilt server installed with the official Quilt installer, strict metadata resolution, SHA-256 verification, and official Pterodactyl Java images.",
        files=server_properties(),
        done=("Done (",),
        stop="stop",
        installation_container="ghcr.io/pelican-eggs/yolks:java_21",
        installation_entrypoint="bash",
        installation_script=QUILT_INSTALL,
        startup_commands=java_startup_commands(
            "-jar quilt-server-launch.jar nogui", optimized=False
        ),
        docker_images=JAVA_IMAGES_ALL,
        variables=variables,
        features=("eula", "java_version"),
    )


FORGE_INSTALL = r'''#!/bin/bash
set -euo pipefail

cd /mnt/server

if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
  metadata="$(curl -fsSL https://maven.minecraftforge.net/net/minecraftforge/forge/maven-metadata.xml)"
  coordinate="$(grep -oE '<release>[^<]+</release>' <<<"${metadata}" | sed -E 's:</?release>::g' | head -n1)"
else
  case "${FORGE_BUILD}" in
    latest|recommended)
      promotions="$(curl -fsSL https://files.minecraftforge.net/maven/net/minecraftforge/forge/promotions_slim.json)"
      build="$(jq -er --arg key "${MINECRAFT_VERSION}-${FORGE_BUILD}" '.promos[$key]' <<<"${promotions}")"
      coordinate="${MINECRAFT_VERSION}-${build}"
      ;;
    *) coordinate="${MINECRAFT_VERSION}-${FORGE_BUILD}" ;;
  esac
fi
[[ -n "${coordinate}" ]] || { echo "No Forge version matched the request." >&2; exit 1; }
installer="forge-${coordinate}-installer.jar"
base_url="https://maven.minecraftforge.net/net/minecraftforge/forge/${coordinate}/${installer}"
curl -fL --retry 3 --retry-delay 2 -o "${installer}.part" "${base_url}"
expected_hash="$(curl -fsSL "${base_url}.sha256")"
printf '%s  %s\n' "${expected_hash}" "${installer}.part" | sha256sum -c -
mv -f "${installer}.part" "${installer}"
java -jar "${installer}" --installServer
rm -f "${installer}" "${installer}.log"
args_file="$(find libraries/net/minecraftforge/forge -type f -name unix_args.txt -print | sort -V | tail -n1)"
[[ -n "${args_file}" ]] || { echo "Forge unix_args.txt was not created." >&2; exit 1; }
ln -sfn "${args_file}" unix_args.txt
mkdir -p mods
printf '%s\n' "${coordinate}" > .egg-version
echo "Installed Forge ${coordinate}."
'''


def forge_egg() -> Egg:
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Minecraft version, or latest for the current Forge release.", "Версія Minecraft або latest для поточного Forge release.", "MINECRAFT_VERSION", "1.21.8", "required", "string", "max:32"),
        var("Forge Build", "Збірка Forge", "Exact Forge build, latest, or recommended. Modern Forge only.", "Точна збірка Forge, latest або recommended. Лише сучасний Forge.", "FORGE_BUILD", "latest", "required", "string", "max:64"),
        *minecraft_server_variables(),
    )
    return Egg(
        slug="forge",
        name="Forge",
        description="A modern Forge server with strict promotion/Maven resolution, SHA-256 verification, native Calagopus configuration, and official Pterodactyl Java images.",
        files=server_properties(),
        done=("Done (",),
        stop="stop",
        installation_container="ghcr.io/pelican-eggs/yolks:java_21",
        installation_entrypoint="bash",
        installation_script=FORGE_INSTALL,
        startup_commands=java_startup_commands("@unix_args.txt nogui", optimized=False),
        docker_images=JAVA_IMAGES_MODERN,
        variables=variables,
        features=("eula", "java_version"),
    )


NEOFORGE_INSTALL = r'''#!/bin/bash
set -euo pipefail

cd /mnt/server

metadata="$(curl -fsSL https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml)"
versions="$(grep -oE '<version>[^<]+</version>' <<<"${metadata}" | sed -E 's:</?version>::g')"
if [[ "${NEOFORGE_VERSION}" == "latest" ]]; then
  if [[ "${MINECRAFT_VERSION}" == "latest" ]]; then
    version="$(grep -v -- '-' <<<"${versions}" | sort -V | tail -n1)"
  else
    case "${MINECRAFT_VERSION}" in
      1.*) prefix="${MINECRAFT_VERSION#1.}." ;;
      *.*.*) prefix="${MINECRAFT_VERSION}." ;;
      *.*) prefix="${MINECRAFT_VERSION}.0." ;;
      *) echo "Unsupported Minecraft version format: ${MINECRAFT_VERSION}" >&2; exit 1 ;;
    esac
    version="$(awk -v prefix="${prefix}" 'index($0, prefix) == 1' <<<"${versions}" | grep -v -- '-' | sort -V | tail -n1)"
  fi
else
  version="${NEOFORGE_VERSION}"
fi
[[ -n "${version}" ]] || { echo "No stable NeoForge version matched the request." >&2; exit 1; }
installer="neoforge-${version}-installer.jar"
base_url="https://maven.neoforged.net/releases/net/neoforged/neoforge/${version}/${installer}"
curl -fL --retry 3 --retry-delay 2 -o "${installer}.part" "${base_url}"
expected_hash="$(curl -fsSL "${base_url}.sha256")"
printf '%s  %s\n' "${expected_hash}" "${installer}.part" | sha256sum -c -
mv -f "${installer}.part" "${installer}"
java -jar "${installer}" --installServer
rm -f "${installer}" "${installer}.log"
args_file="$(find libraries/net/neoforged/neoforge -type f -name unix_args.txt -print | sort -V | tail -n1)"
[[ -n "${args_file}" ]] || { echo "NeoForge unix_args.txt was not created." >&2; exit 1; }
ln -sfn "${args_file}" unix_args.txt
mkdir -p mods
printf '%s\n' "${version}" > .egg-version
echo "Installed NeoForge ${version}."
'''


def neoforge_egg() -> Egg:
    variables = (
        var("Minecraft Version", "Версія Minecraft", "Minecraft version used to select a stable NeoForge release, or latest.", "Версія Minecraft для вибору стабільного NeoForge release або latest.", "MINECRAFT_VERSION", "1.21.1", "required", "string", "max:32"),
        var("NeoForge Version", "Версія NeoForge", "Exact NeoForge version or latest stable for Minecraft.", "Точна версія NeoForge або latest стабільна для Minecraft.", "NEOFORGE_VERSION", "latest", "required", "string", "max:64"),
        *minecraft_server_variables(),
    )
    return Egg(
        slug="neoforge",
        name="NeoForge",
        description="A modern NeoForge server with strict Maven metadata resolution, SHA-256 verification, native Calagopus configuration, and official Pterodactyl Java images.",
        files=server_properties(),
        done=("Done (",),
        stop="stop",
        installation_container="ghcr.io/pelican-eggs/yolks:java_21",
        installation_entrypoint="bash",
        installation_script=NEOFORGE_INSTALL,
        startup_commands=java_startup_commands("@unix_args.txt nogui", optimized=False),
        docker_images=JAVA_IMAGES_MODERN,
        variables=variables,
        features=("eula", "java_version"),
    )


RUST_INSTALL = r'''#!/bin/bash
set -euo pipefail

steam_archive="$(mktemp)"
trap 'rm -f "${steam_archive}"' EXIT
mkdir -p /mnt/server/steamcmd /mnt/server/steamapps
curl -fL --retry 3 --retry-delay 2 -o "${steam_archive}" https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz
tar -xzf "${steam_archive}" -C /mnt/server/steamcmd
HOME=/mnt/server /mnt/server/steamcmd/steamcmd.sh +force_install_dir /mnt/server +login anonymous +app_update 258550 ${SRCDS_BETAID:+-beta ${SRCDS_BETAID}} validate +quit
mkdir -p /mnt/server/.steam/sdk32 /mnt/server/.steam/sdk64
cp /mnt/server/steamcmd/linux32/steamclient.so /mnt/server/.steam/sdk32/steamclient.so
cp /mnt/server/steamcmd/linux64/steamclient.so /mnt/server/.steam/sdk64/steamclient.so
mkdir -p /mnt/server/server
echo "Installed Rust Dedicated Server."
'''


def rust_egg() -> Egg:
    variables = (
        var("Modding Framework", "Фреймворк модифікацій", "Runtime framework managed by the official Pterodactyl Rust image.", "Фреймворк, яким керує офіційний Rust-образ Pterodactyl.", "FRAMEWORK", "vanilla", "required", "string", "in:vanilla,carbon,oxide"),
        var("Automatic Updates", "Автоматичні оновлення", "Update the stable Rust branch through SteamCMD when the official runtime image starts.", "Оновлювати стабільну гілку Rust через SteamCMD під час запуску офіційного runtime-образу.", "AUTO_UPDATE", "1", "required", "boolean"),
        var("Steam Branch", "Гілка Steam", "Optional beta branch used during installation. Disable Automatic Updates for beta branches because the runtime updater targets stable.", "Необов'язкова beta-гілка для встановлення. Для beta-гілок вимкніть автоматичні оновлення, бо runtime-updater оновлює stable.", "SRCDS_BETAID", "", "nullable", "string", "max:64"),
        var("Server Name", "Назва сервера", "Name displayed in the Rust server list.", "Назва у списку серверів Rust.", "HOSTNAME", "A Rust Server", "required", "string", "max:64"),
        var("Description", "Опис", "Description displayed in the Rust server list.", "Опис у списку серверів Rust.", "DESCRIPTION", "", "nullable", "string", "max:1024"),
        var("Website URL", "URL сайту", "Optional server website URL.", "Необов'язковий URL сайту сервера.", "SERVER_URL", "", "nullable", "url"),
        var("Header Image", "Зображення заголовка", "Optional direct URL to the server header image.", "Необов'язковий прямий URL зображення сервера.", "SERVER_IMG", "", "nullable", "url"),
        var("Logo Image", "Логотип", "Optional direct URL to the server logo.", "Необов'язковий прямий URL логотипа сервера.", "SERVER_LOGO", "", "nullable", "url"),
        var("Server Tags", "Теги сервера", "Comma-separated Rust browser tags.", "Теги браузера Rust через кому.", "SERVER_TAGS", "", "nullable", "string", "max:128"),
        var("Identity", "Ідентифікатор", "Save directory identity.", "Ідентифікатор каталогу збережень.", "SERVER_IDENTITY", "rust", "required", "string", "regex:/^[A-Za-z0-9._-]+$/", "max:64"),
        var("Game Mode", "Режим гри", "Rust game mode.", "Режим гри Rust.", "GAMEMODE", "vanilla", "required", "string", "max:32"),
        var("Level", "Тип карти", "Rust level generator.", "Генератор карти Rust.", "LEVEL", "Procedural Map", "required", "string", "max:64"),
        var("Maximum Players", "Максимум гравців", "Maximum simultaneous players.", "Максимальна кількість одночасних гравців.", "MAX_PLAYERS", "50", "required", "integer", "min:1", "max:1000"),
        var("World Size", "Розмір світу", "Procedural map size.", "Розмір процедурної карти.", "WORLD_SIZE", "3500", "required", "integer", "min:1000", "max:6000"),
        var("World Seed", "Seed світу", "Procedural map seed.", "Seed процедурної карти.", "WORLD_SEED", "0", "required", "string", "max:32"),
        var("Custom Map URL", "URL власної карти", "Direct URL required by the Custom Map startup profile.", "Прямий URL, обов'язковий для профілю запуску Custom Map.", "MAP_URL", "", "nullable", "url"),
        var("RCON Port", "Порт RCON", "Allocated RCON port.", "Виділений порт RCON.", "RCON_PORT", "28016", "required", "integer", "min:1", "max:65535"),
        var("RCON Password", "Пароль RCON", "RCON password.", "Пароль RCON.", "RCON_PASS", "change-me-now", "required", "string", "min:8", "max:64", secret=True),
        var("Query Port", "Query-порт", "Allocated Steam query port.", "Виділений Steam query-порт.", "QUERY_PORT", "28017", "required", "integer", "min:1", "max:65535"),
        var("Companion App Port", "Порт застосунку", "Rust companion app port; -1 disables it.", "Порт застосунку Rust; -1 вимикає його.", "APP_PORT", "28082", "required", "integer", "min:-1", "max:65535"),
        var("Companion Public IP", "Публічна IP застосунку", "Optional public IP advertised to the companion app.", "Необов'язкова публічна IP для застосунку.", "APP_PUBLIC_IP", "", "nullable", "ip"),
        var("Save Interval", "Інтервал збереження", "Automatic save interval in seconds.", "Інтервал автозбереження у секундах.", "SAVEINTERVAL", "300", "required", "integer", "min:30", "max:3600"),
        var("Additional Arguments", "Додаткові аргументи", "Advanced RustDedicated arguments.", "Додаткові аргументи RustDedicated.", "ADDITIONAL_ARGS", "", "nullable", "string", "max:2048"),
    )
    startup_common = (
        'exec ./RustDedicated -batchmode -nographics '
        '+server.port {{SERVER_PORT}} +server.queryport {{QUERY_PORT}} '
        '+server.identity "{{SERVER_IDENTITY}}" +server.gamemode "{{GAMEMODE}}" '
        '+rcon.port {{RCON_PORT}} +rcon.ip 0.0.0.0 +rcon.web true '
        '+server.hostname "{{HOSTNAME}}" +server.description "{{DESCRIPTION}}" '
        '+server.url "{{SERVER_URL}}" +server.headerimage "{{SERVER_IMG}}" '
        '+server.logoimage "{{SERVER_LOGO}}" +server.maxplayers {{MAX_PLAYERS}} '
        '+rcon.password "{{RCON_PASS}}" +server.saveinterval {{SAVEINTERVAL}} '
        '+app.port {{APP_PORT}} +app.publicip "{{APP_PUBLIC_IP}}" '
        '+server.tags "{{SERVER_TAGS}}" -logfile logs/server.log '
    )
    return Egg(
        slug="rust",
        name="Rust",
        description="A clean Rust Dedicated Server using the official Pterodactyl Rust image, SteamCMD installation, optional Carbon/Oxide support, and native Calagopus variables.",
        files={},
        done=("Server startup complete",),
        stop="quit",
        installation_container="ghcr.io/pterodactyl/installers:debian",
        installation_entrypoint="bash",
        installation_script=RUST_INSTALL,
        startup_commands={
            "Procedural Map": f'{startup_common}+server.level "{{{{LEVEL}}}}" +server.worldsize {{{{WORLD_SIZE}}}} +server.seed "{{{{WORLD_SEED}}}}" {{{{ADDITIONAL_ARGS}}}}',
            "Custom Map": f'{startup_common}+server.levelurl "{{{{MAP_URL}}}}" {{{{ADDITIONAL_ARGS}}}}',
        },
        docker_images={"Rust": "ghcr.io/pterodactyl/games:rust"},
        variables=variables,
    )


def eggs() -> tuple[Egg, ...]:
    return (
        paper_egg(),
        velocity_egg(),
        vialimbo_egg(),
        youer_egg(),
        fabric_egg(),
        quilt_egg(),
        forge_egg(),
        neoforge_egg(),
        rust_egg(),
    )


def validate(all_eggs: tuple[Egg, ...]) -> None:
    if len(all_eggs) != 9:
        raise ValueError(f"expected 9 Eggs, got {len(all_eggs)}")
    if len({egg.slug for egg in all_eggs}) != len(all_eggs):
        raise ValueError("Egg slugs are not unique")
    if len({egg.egg_uuid for egg in all_eggs}) != len(all_eggs):
        raise ValueError("Egg UUIDs are not unique")

    banned = (
        "ptero-eggs",
        "sturdystubs",
        "parkervcp",
        "sneakyhub",
        "ua.tensa",
    )
    for egg in all_eggs:
        data = egg.export()
        if data["author"] != AUTHOR:
            raise ValueError(f"{egg.slug}: invalid author")
        if not data["startup_commands"]:
            raise ValueError(f"{egg.slug}: startup command is required")
        if len(set(data["startup_commands"].values())) != len(data["startup_commands"]):
            raise ValueError(f"{egg.slug}: duplicate startup commands")
        if len(set(data["docker_images"].values())) != len(data["docker_images"]):
            raise ValueError(f"{egg.slug}: duplicate Docker images")
        if egg.slug != "rust" and any(
            not image.startswith("ghcr.io/pterodactyl/yolks:java_")
            for image in data["docker_images"].values()
        ):
            raise ValueError(f"{egg.slug}: non-Pterodactyl Java runtime image")
        env_names = [variable["env_variable"] for variable in data["variables"]]
        if len(set(env_names)) != len(env_names):
            raise ValueError(f"{egg.slug}: duplicate environment variables")
        serialized = yaml.dump(
            data, Dumper=EggDumper, allow_unicode=True, sort_keys=False
        )
        for token in banned:
            if token.lower() in serialized.lower():
                raise ValueError(f"{egg.slug}: banned legacy token {token!r}")


def main() -> None:
    all_eggs = eggs()
    validate(all_eggs)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    root_checksums: list[str] = []
    for egg in all_eggs:
        egg_dir = OUTPUT_DIR / egg.slug
        egg_dir.mkdir(parents=True, exist_ok=True)
        output = yaml.dump(
            egg.export(),
            Dumper=EggDumper,
            allow_unicode=True,
            sort_keys=False,
            width=120,
        )
        path = egg_dir / "egg.yaml"
        path.write_text(output, encoding="utf-8")
        digest = hashlib.sha256(output.encode("utf-8")).hexdigest()
        root_checksums.append(f"{digest}  {path.relative_to(OUTPUT_DIR)}")

    (OUTPUT_DIR / "SHA256SUMS").write_text(
        "\n".join(root_checksums) + "\n", encoding="utf-8"
    )
    print(f"Generated {len(all_eggs)} Calagopus Egg packages in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
