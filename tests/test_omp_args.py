"""lib/omp_args.py: strict MCP set, class MCP as Agent Plugins package, role kit."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

LIB = Path(__file__).resolve().parents[1] / "lib"


def args(conf, work, env):
    out = subprocess.run([str(LIB / "omp_args.py"), str(conf), str(work)], env=env,
                         capture_output=True, text=True, check=True).stdout
    return shlex.split(out)


def flag(a, name):
    return [a[i + 1] for i, x in enumerate(a) if x == name]


class OmpArgsTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="sc-omp-test-")
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.env = {**os.environ, "XDG_RUNTIME_DIR": str(self.root / "run")}
        self.cls = self.root / "My Class"
        (self.cls / ".claude" / "skills").mkdir(parents=True)
        (self.cls / "system.md").write_text("class rules")
        (self.cls / "mcp.json").write_text(json.dumps({"mcpServers": {
            "gimp": {"command": "/opt/gimp/python", "args": ["client.py"]},
            "docs": {"type": "http", "url": "https://example.org/mcp"}}}))
        self.proj = self.root / "proj"
        self.proj.mkdir()

    def test_class_servers_come_from_a_plugin_and_are_the_only_ones(self):
        a = args(self.cls, self.proj, self.env)
        self.assertEqual(flag(a, "--only-mcp"), ["sc-my-class:gimp,sc-my-class:docs"])
        self.assertEqual(flag(a, "--skill"), [str(self.cls / ".claude" / "skills")])
        self.assertEqual(flag(a, "--append-system-prompt"), ["class rules"])
        d = Path(flag(a, "--plugin-dir")[0])
        self.assertEqual(json.loads((d / "plugin.json").read_text())["name"], "sc-my-class")
        mcp = json.loads((d / "mcp.json").read_text())["mcpServers"]
        # plugin commands must be bare names: absolute paths go through env
        self.assertEqual(mcp["gimp"], {"type": "stdio", "command": "env", "args": ["/opt/gimp/python", "client.py"]})
        self.assertEqual(mcp["docs"], {"type": "streamable-http", "url": "https://example.org/mcp"})

    def test_role_without_mcp_json_gets_no_servers_and_memory_hooks(self):
        role = self.root / "role"
        (role / "memory").mkdir(parents=True)
        (role / "memory" / "MEMORY.md").write_text("index line")
        a = args(role, role, self.env)
        self.assertEqual(flag(a, "--only-mcp"), ["sc-no-mcp"])
        self.assertEqual(flag(a, "--plugin-dir"), [])
        self.assertIn("index line", flag(a, "--append-system-prompt")[0])
        self.assertEqual(flag(a, "-e"), [str(LIB / "omp-role.ts")])


if __name__ == "__main__":
    unittest.main()
