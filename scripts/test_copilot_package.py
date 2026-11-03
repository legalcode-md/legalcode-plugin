"""Regression checks for dual-host packaging and unresolved-auth release guards."""

import json
import tempfile
import unittest
import unittest.mock
import urllib.request
from pathlib import Path

import jsonschema

import build_copilot_package as build


class CopilotPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas = {}
        for name, (url, _) in build.SCHEMAS.items():
            with urllib.request.urlopen(url, timeout=30) as response:
                cls.schemas[name] = json.load(response)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.package = Path(self.temporary.name)
        for name, data in build.compile_files(None, preflight=True).items():
            target = self.package / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    def edit_json(self, name, change):
        path = self.package / name
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data))

    def test_unregistered_release_is_refused(self):
        with self.assertRaisesRegex(ValueError, "authentication is not registered"):
            build.compile_files(None)

    def test_package_has_no_repository_only_files(self):
        names = {p.relative_to(self.package).as_posix() for p in self.package.rglob("*") if p.is_file()}
        self.assertEqual(names, build.EXPECTED_FILES)
        for name in ["README.md", "LICENSE", "chat-instructions.md"]:
            self.assertFalse((self.package / name).exists(), name)

    def test_unexpected_root_file_is_refused(self):
        (self.package / "README.md").write_text("# Legalcode\n")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_microsoft_branded_name_is_refused(self):
        self.edit_json("manifest.json", lambda d: d["name"].update(full="Legalcode for Microsoft 365 Copilot"))
        with self.assertRaisesRegex(ValueError, "Microsoft product branding"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_extensionless_skill_license_is_refused(self):
        (self.package / build.SKILL / "LICENSE").write_bytes(b"MIT License\n")
        with self.assertRaisesRegex(ValueError, r"Unsupported Microsoft skill file extension '\(no extension\)'"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_unsupported_skill_companion_is_refused(self):
        (self.package / build.SKILL / "payload.exe").write_bytes(b"not executable")
        with self.assertRaisesRegex(ValueError, r"Unsupported Microsoft skill file extension '\.exe'"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_validation_only_reference_cannot_ship(self):
        with self.assertRaisesRegex(ValueError, "registration is required"):
            build.validate(self.package, self.schemas)

    def test_chat_instruction_file_is_resolved(self):
        agent = json.loads((self.package / "declarativeAgent.json").read_text())
        self.assertEqual(agent["instructions"], build.INSTRUCTIONS.read_text())
        self.assertNotIn("github.com", agent["instructions"])
        self.assertLessEqual(len(agent["instructions"]), 8000)
        build.validate(self.package, self.schemas, preflight=True)

    def test_instruction_urls_and_symbols_are_refused(self):
        original = build.INSTRUCTIONS.read_text()
        for extra, message in [("See https://example.com.", "URLs"), ("Search \u2192 Fetch.", "plain text")]:
            self.edit_json("declarativeAgent.json", lambda d: d.update(instructions=original + extra))
            with unittest.mock.patch.object(build, "INSTRUCTIONS") as path:
                path.read_text.return_value = original + extra
                with self.assertRaisesRegex(ValueError, message):
                    build.validate(self.package, self.schemas, preflight=True)

    def test_cowork_only_manifest_cannot_pass(self):
        self.edit_json("manifest.json", lambda d: d.pop("copilotAgents"))
        with self.assertRaisesRegex(ValueError, "capabilities|Chat agent"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_opaque_microsoft_reference_is_preserved(self):
        reference = "dGVuYW50IyNyZWdpc3RyYXRpb24="
        self.edit_json("ai-plugin.json", lambda d: d["runtimes"][0]["auth"].update(reference_id=reference))
        build.validate(self.package, self.schemas)
        plugin = json.loads((self.package / "ai-plugin.json").read_text())
        self.assertEqual(plugin["runtimes"][0]["auth"]["reference_id"], reference)

    def test_anonymous_chat_runtime_is_refused(self):
        self.edit_json("ai-plugin.json", lambda d: d["runtimes"][0].update(auth={"type": "None"}))
        with self.assertRaises(ValueError):
            build.validate(self.package, self.schemas, preflight=True)

    def test_unexpected_endpoint_is_refused(self):
        self.edit_json("ai-plugin.json", lambda d: d["runtimes"][0]["spec"].update(url="https://example.com/mcp"))
        with self.assertRaisesRegex(ValueError, "remote MCP runtime"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_instructions_over_platform_limit_are_refused(self):
        instructions = "x" * 8001
        self.edit_json("declarativeAgent.json", lambda d: d.update(instructions=instructions))
        with self.assertRaises(jsonschema.ValidationError):
            build.validate(self.package, self.schemas, preflight=True)

    def test_stable_app_identity_is_preserved(self):
        self.edit_json("manifest.json", lambda d: d.update(id="11111111-1111-4111-8111-111111111111"))
        with self.assertRaisesRegex(ValueError, "identity must remain stable"):
            build.validate(self.package, self.schemas, preflight=True)

    def test_unrequested_graph_access_is_refused(self):
        self.edit_json("manifest.json", lambda d: d.update(authorization={
            "permissions": {"resourceSpecific": [{"name": "Chat.Read.Chat", "type": "Application"}]}
        }))
        with self.assertRaises((ValueError, jsonschema.ValidationError)):
            build.validate(self.package, self.schemas, preflight=True)


if __name__ == "__main__":
    unittest.main()
