#!/usr/bin/env python3
"""Validate and build Legalcode for Copilot Chat and Cowork."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
import urllib.request
import zipfile
from pathlib import Path

import jsonschema
from PIL import Image

from validate_claude_package import TOOLS, prose_links

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "plugins/legalcode-copilot"
CLAUDE = ROOT / "plugins/legalcode-claude"
SKILL = "skills/legalcode-mcp-guide"
# Repository-only sources: Microsoft certification rejects README, LICENSE and
# instruction source files as unexpected package content (1.1.0 review, 2026-11-03).
INSTRUCTIONS = ROOT / "copilot/chat-instructions.md"
INSTRUCTIONS_REFERENCE = "$[file('../../copilot/chat-instructions.md')]"
SCHEMA_URL = "https://developer.microsoft.com/json-schemas/teams/v1.29/MicrosoftTeams.schema.json"
# Pin sorted, compact JSON so CDN whitespace changes do not alter the contract digest.
SCHEMA_SHA256 = "d8df4e18f6106933570768d68a2374185a1a3d8b07acb782469e17a30920dab7"
AGENT_SCHEMA_URL = "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.8/schema.json"
PLUGIN_SCHEMA_URL = "https://developer.microsoft.com/json-schemas/copilot/plugin/v2.4/schema.json"
SCHEMAS = {
    "manifest.json": (SCHEMA_URL, SCHEMA_SHA256),
    "declarativeAgent.json": (AGENT_SCHEMA_URL, "256da67e88350423104a3a47cffef940b694585b0542b304ed950d5de4a2cb8c"),
    "ai-plugin.json": (PLUGIN_SCHEMA_URL, "8a2446d1caa8071f6575251b37d99121819a829bf139036e7292d30f1c927ddf"),
}
APP_ID = "4d9bbf6d-eefd-474f-b001-5751d7bd8e42"
MCP_URL = "https://mcp.legalcode.md/mcp"
AUTH_TEMPLATE = "${{LEGALCODE_MCP_AUTH_ID}}"
PREFLIGHT_AUTH = "LOCAL_VALIDATION_ONLY"
# Microsoft rejects extensionless companion files, including conventional LICENSE files.
# https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/declarative-agent-skills#supported-file-and-script-types
SKILL_FILE_EXTENSIONS = {
    ".json", ".xml", ".yaml", ".yml", ".ini", ".config", ".utf8", ".docx", ".doc",
    ".docm", ".pdf", ".txt", ".rtf", ".md", ".ppt", ".pptx", ".ppsm", ".xlsx",
    ".xls", ".xlsm", ".csv", ".tsv", ".html", ".htm", ".png", ".jpg", ".jpeg",
    ".gif", ".bmp", ".log", ".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".sh", ".bash",
}
EXPECTED_FILES = {
    "manifest.json", "color.png", "outline.png", "declarativeAgent.json", "ai-plugin.json",
    f"{SKILL}/SKILL.md", f"{SKILL}/references/tool-examples.json",
}
# Store policy 1140.1.1: names stay hub-agnostic and free of Microsoft product branding.
MICROSOFT_BRANDING = re.compile(r"\b(?:microsoft|copilot|teams|office|outlook|365)\b", re.IGNORECASE)
SECRET = re.compile(
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    rb"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,})\b|"
    rb'"(?:access_token|refresh_token|client_secret|password)"\s*:\s*"[^"\s]+"'
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_skill_file_types(names: set[str]) -> None:
    for name in sorted(names):
        if name.startswith(f"{SKILL}/"):
            extension = Path(name).suffix.lower()
            require(extension in SKILL_FILE_EXTENSIONS,
                    f"Unsupported Microsoft skill file extension '{extension or '(no extension)'}': {name}")


def validate(package: Path, schemas: dict, *, preflight: bool = False) -> dict:
    paths = sorted(package.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "Symlinks are not allowed")
    files = {p.relative_to(package).as_posix() for p in paths if p.is_file()}
    validate_skill_file_types(files)
    require(files == EXPECTED_FILES, f"Package inventory differs: {files ^ EXPECTED_FILES}")
    for name in files:
        data = (package / name).read_bytes()
        require(len(data) < 256 * 1024, f"Oversized file: {name}")
        require(not SECRET.search(data), f"Possible secret: {name}")
        require(b"${{" not in data, f"Unresolved template variable: {name}")
        require(b"$[file(" not in data, f"Unresolved file reference: {name}")

    manifest = json.loads((package / "manifest.json").read_text())
    # Microsoft's unused extensionFunction definition uses JS Unicode regex syntax
    # (\p{L}) that Python's metaschema regex checker cannot compile. Validate the
    # actual manifest; its selected definitions use Python-compatible patterns.
    for name, schema in schemas.items():
        document = json.loads((package / name).read_text())
        validator = jsonschema.validators.validator_for(schema)
        validator(schema, format_checker=jsonschema.FormatChecker()).validate(document)
        require(document["$schema"] == SCHEMAS[name][0], f"Unexpected schema: {name}")
    require(manifest["$schema"] == SCHEMA_URL, "Unexpected manifest schema")
    require(manifest["id"] == APP_ID, "Existing app identity must remain stable")
    require(manifest["agentSkills"] == [{"folder": SKILL}], "Expected one guide with a ZIP-relative path")
    connectors = manifest["agentConnectors"]
    require(len(connectors) == 1, "Expected one hosted connector")
    require(connectors[0]["toolSource"] == {
        "remoteMcpServer": {"mcpServerUrl": "https://mcp.legalcode.md/mcp"}
    }, "Cowork DCR requires the hosted URL and omitted authorization configuration")
    require(set(manifest) == {
        "$schema", "manifestVersion", "version", "id", "developer", "name",
        "description", "icons", "accentColor", "agentSkills", "agentConnectors", "copilotAgents",
    }, "Unexpected app capabilities or permissions")
    require(manifest.get("copilotAgents") == {
        "declarativeAgents": [{"id": "legalcode-chat", "file": "declarativeAgent.json"}]
    }, "Copilot Chat agent is missing or incorrectly referenced")
    agent = json.loads((package / "declarativeAgent.json").read_text())
    require(set(agent) == {"$schema", "version", "name", "description", "instructions",
                           "conversation_starters", "actions"}, "Unexpected Chat capabilities")
    require(agent["name"] == "Legalcode", "Chat agent name differs")
    require(agent["actions"] == [{"id": "legalcode-mcp", "file": "ai-plugin.json"}],
            "Chat must reference the authenticated MCP action")
    for field in ("short", "full"):
        require(not MICROSOFT_BRANDING.search(manifest["name"][field]),
                f"App {field} name must not use Microsoft product branding")
    instructions = INSTRUCTIONS.read_text()
    require(agent["instructions"] == instructions, "Chat instructions were not embedded correctly")
    # Validation guideline: agent instructions carry no URLs, emojis, symbols or hidden characters.
    require(not re.search(r"https?://|www\.|\b[\w-]+\.(?:md|com|org|net|io|is|eu)\b", instructions),
            "Chat instructions must not contain URLs")
    require(all(c == "\n" or " " <= c <= "~" or unicodedata.category(c).startswith("L") for c in instructions),
            "Chat instructions must contain only plain text characters")
    require(0 < len(instructions) <= 8000, "Chat instructions exceed Microsoft's 8000-character limit")
    require(all(tool in instructions for tool in TOOLS), "Chat instructions omit a Legalcode tool")
    guide_digest = hashlib.sha256((package / SKILL / "SKILL.md").read_bytes()).hexdigest()
    reviewed_digest = (ROOT / "copilot/chat-guide-source.sha256").read_text().split()[0]
    require(guide_digest == reviewed_digest, "Canonical guide changed; review the Chat adaptation")
    plugin = json.loads((package / "ai-plugin.json").read_text())
    require(plugin["namespace"] == "legalcode" and plugin["functions"] == [],
            "Chat must use dynamic discovery of the connected tool schemas")
    require(len(plugin["runtimes"]) == 1, "Expected one Chat MCP runtime")
    runtime = plugin["runtimes"][0]
    auth_id = runtime.get("auth", {}).get("reference_id", "")
    require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+=-]{5,511}", auth_id)),
            "Invalid Microsoft OAuth registration reference")
    require(preflight or auth_id != PREFLIGHT_AUTH,
            "Microsoft OAuth registration is required before building an upload ZIP")
    require(runtime == {
        "type": "RemoteMCPServer", "spec": {"url": MCP_URL}, "run_for_functions": ["*"],
        "auth": {"type": "OAuthPluginVault", "reference_id": auth_id},
    }, "Chat requires an authenticated remote MCP runtime; anonymous fallback is forbidden")
    require(manifest["icons"] == {"color": "color.png", "outline": "outline.png"}, "Icon paths differ")
    require(manifest["developer"]["privacyUrl"] == "https://legalcode.md/privacy", "Privacy URL differs")
    require(manifest["developer"]["termsOfUseUrl"] == "https://legalcode.md/terms", "Terms URL differs")

    for name, size in [("color.png", (192, 192)), ("outline.png", (32, 32))]:
        with Image.open(package / name) as icon:
            require(icon.format == "PNG" and icon.size == size, f"Invalid icon: {name}")
            if name == "outline.png":
                pixels = list(icon.convert("RGBA").getdata())
                require(any(p[3] == 0 for p in pixels), "Outline needs transparency")
                require(all(p[:3] == (255, 255, 255) for p in pixels if p[3]), "Outline must be white")

    # Shared source equality prevents Microsoft and Claude research instructions drifting.
    for name in ["SKILL.md", "references/tool-examples.json"]:
        require((package / SKILL / name).read_bytes() == (CLAUDE / SKILL / name).read_bytes(),
                f"Guide differs from current Claude source: {name}")
    subprocess.run(["skills-ref", "validate", str(package / SKILL)], check=True)
    for name in [f"{SKILL}/SKILL.md"]:
        path = package / name
        text = path.read_text()
        for target in prose_links(text):
            target = target.split(' "')[0].split("#")[0]
            if not target or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            resolved = (path.parent / target).resolve()
            require(resolved.is_relative_to(package.resolve()) and resolved.is_file(),
                    f"Missing or unsafe reference: {name}: {target}")
        require("https://github.com/legalcode-md/skills" in text and "CATALOG.md" in text
                and "skills/jurisdictions" in text, f"Missing optional skill references: {name}")
    examples = json.loads((package / SKILL / "references/tool-examples.json").read_text())
    require({e["tool"] for e in examples["examples"]} == TOOLS, "Seven-tool contract differs")
    return manifest


def compile_files(auth_id: str | None, *, preflight: bool = False) -> dict[str, bytes]:
    paths = list(PACKAGE.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "Symlinks are not allowed")
    names = {p.relative_to(PACKAGE).as_posix() for p in paths if p.is_file()}
    validate_skill_file_types(names)
    require(names == EXPECTED_FILES, f"Package inventory differs: {names ^ EXPECTED_FILES}")
    files = {name: (PACKAGE / name).read_bytes() for name in sorted(names)}
    agent = json.loads(files["declarativeAgent.json"])
    require(agent["instructions"] == INSTRUCTIONS_REFERENCE,
            "Chat source must reference the reviewed instruction file")
    agent["instructions"] = INSTRUCTIONS.read_text()
    files["declarativeAgent.json"] = (json.dumps(agent, indent=2, ensure_ascii=False) + "\n").encode()
    plugin = json.loads(files["ai-plugin.json"])
    reference = plugin["runtimes"][0]["auth"]["reference_id"]
    if reference == AUTH_TEMPLATE:
        require(bool(auth_id) or preflight,
                "Chat authentication is not registered. Run the copilot provisioning workflow, "
                "then set LEGALCODE_MCP_AUTH_ID or pass --auth-config-id. No upload ZIP was created.")
        plugin["runtimes"][0]["auth"]["reference_id"] = auth_id or PREFLIGHT_AUTH
    elif auth_id:
        require(auth_id == reference, "Supplied OAuth reference differs from the registered source")
    files["ai-plugin.json"] = (json.dumps(plugin, indent=2) + "\n").encode()
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate locally without producing an upload ZIP")
    parser.add_argument("--auth-config-id", default=os.environ.get("LEGALCODE_MCP_AUTH_ID"),
                        help="Microsoft OAuth registration reference, never a client secret or token")
    args = parser.parse_args()
    schemas = {}
    for name, (url, digest) in SCHEMAS.items():
        with urllib.request.urlopen(url, timeout=30) as response:
            schema = json.load(response)
        canonical = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(canonical).hexdigest() == digest,
                f"Official schema changed: {url}; review before updating the pinned hash")
        schemas[name] = schema
    files = compile_files(args.auth_config_id, preflight=args.check)
    with tempfile.TemporaryDirectory(prefix="legalcode-copilot-compile-") as temporary:
        compiled = Path(temporary)
        for name, data in files.items():
            target = compiled / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        manifest = validate(compiled, schemas, preflight=args.check)
    if args.check:
        plugin = json.loads(files["ai-plugin.json"])
        registered = plugin["runtimes"][0]["auth"]["reference_id"] != PREFLIGHT_AUTH
        print(json.dumps({"local_validation": "passed", "hosts_configured": ["Copilot Chat", "Copilot Cowork"],
                          "oauth_reference_configured": registered, "upload_zip_created": False,
                          "live_host_testing": "unverified"}, indent=2))
        return
    output = ROOT / "dist" / f"legalcode-copilot-{manifest['version']}.zip"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="legalcode-copilot-") as temporary:
        archive_path = Path(temporary) / output.name
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, data)
        extracted = Path(temporary) / "extracted"
        with zipfile.ZipFile(archive_path) as archive:
            require(archive.testzip() is None, "ZIP integrity failure")
            archive.extractall(extracted)
        validate(extracted, schemas)
        require(all((extracted / name).read_bytes() == data for name, data in files.items()),
                "Extracted package differs from source")
        output.write_bytes(archive_path.read_bytes())
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n")
    report = {
        "archive": output.name, "version": manifest["version"], "app_id": manifest["id"],
        "bytes": output.stat().st_size, "sha256": digest,
        "schemas": {name: {"url": url, "canonical_json_sha256": digest}
                    for name, (url, digest) in SCHEMAS.items()},
        "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
        "validation": {
            "official_app_agent_plugin_schemas": "passed", "compiled_and_extracted_conformance": "passed",
            "chat_agent_and_authenticated_mcp_action": "passed", "embedded_chat_instructions": "passed",
            "guide_parity_with_claude": "passed", "skills_ref": "passed", "icons": "passed",
            "secret_pattern_scan": "passed", "zip_integrity_and_byte_parity": "passed",
        },
        "limits": ["A supplied OAuth reference must be verified against the Microsoft registration.",
                   "Tenant installation, OAuth consent, live Chat and Cowork research, and Microsoft acceptance are unverified."],
    }
    output.with_suffix(".validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"archive": str(output), "bytes": output.stat().st_size,
                      "files": len(files), "sha256": digest}, indent=2))


if __name__ == "__main__":
    main()
