#!/usr/bin/env python3
"""omp_args CONF_DIR [WORK_DIR] — print omp CLI args (shell-quoted) that give omp the same
role/class kit claude gets. omp reads AGENTS.md/CLAUDE.md, .claude/skills and a root mcp.json
of the working dir itself (a role session runs in the role dir); on top of that:
  system.md + the role's MEMORY.md index  -> --append-system-prompt
  class skills                            -> --skill <class>/.claude/skills
  class mcp.json (outside the project)    -> generated Agent Plugins package, --plugin-dir
  only the profile's MCP servers          -> --only-mcp (like claude's --strict-mcp-config)
  role recall/sync hooks                  -> -e omp-role.ts
  dirs=                                   -> --add-dir
Stdlib only."""
import hashlib, json, os, shlex, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codex_args import memory_block  # noqa: E402  same MEMORY.md block codex gets

LIB = Path(__file__).resolve().parent
PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
NO_SERVER = "sc-no-mcp"  # --only-mcp needs a name; this one matches nothing


def plugin_dir(conf, servers):
    # omp reads a plugin's mcp.json only from inside the plugin root, so it is a copy, per profile
    base = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "sc-omp"
    d = base / hashlib.sha256(str(conf).encode()).hexdigest()[:12]
    d.mkdir(parents=True, exist_ok=True)
    name = "sc-" + "".join(c if c.isalnum() else "-" for c in conf.name.lower()).strip("-")
    (d / "plugin.json").write_text(json.dumps({"$schema": PLUGIN_SCHEMA, "name": name}))
    out = {}
    for n, s in servers.items():
        if s.get("type") in ("http", "sse") or "url" in s:
            out[n] = {"type": "sse" if s.get("type") == "sse" else "streamable-http", "url": s["url"],
                      **({"headers": s["headers"]} if s.get("headers") else {})}
        else:
            cmd, argv = s["command"], list(s.get("args") or [])
            if "/" in cmd:  # plugin commands must be bare names: run absolute paths through env
                cmd, argv = "env", [cmd, *argv]
            out[n] = {"type": "stdio", "command": cmd, **({"args": argv} if argv else {}), **({"env": s["env"]} if s.get("env") else {})}
    (d / "mcp.json").write_text(json.dumps({"$schema": MCP_SCHEMA, "mcpServers": out}, indent=1))
    return d, name


def main(conf, work=""):
    args = ["--yolo"]
    if not conf:
        return args
    conf = Path(conf)
    is_class = bool(work) and Path(work).resolve() != conf.resolve()
    extra = [(conf / "system.md").read_text()] if (conf / "system.md").is_file() else []
    extra += [x for x in (memory_block(conf),) if x]
    if extra:
        args += ["--append-system-prompt", "\n\n".join(extra)]
    if is_class and (conf / ".claude" / "skills").is_dir():
        args += ["--skill", str(conf / ".claude" / "skills")]
    if (conf / "memory").is_dir():
        args += ["-e", str(LIB / "omp-role.ts")]
    servers = json.loads((conf / "mcp.json").read_text()).get("mcpServers", {}) if (conf / "mcp.json").is_file() else {}
    names = list(servers)
    if is_class and servers:
        d, plugin = plugin_dir(conf, servers)
        args += ["--plugin-dir", str(d)]
        names = [f"{plugin}:{n}" for n in servers]  # omp names plugin servers <plugin>:<server>
    args += ["--only-mcp", ",".join(names) or NO_SERVER]
    if (conf / ".agent").is_file():
        for line in (conf / ".agent").read_text().splitlines():
            if line.startswith("dirs="):
                args += [a for d in line[5:].split(",") if os.path.isdir(d) for a in ("--add-dir", d)]
    return args


if __name__ == "__main__":
    pos = [x for x in sys.argv[1:] if x != "--check"]
    a = main(*(pos + ["", ""])[:2])
    if "--check" in sys.argv:
        assert shlex.split(" ".join(map(shlex.quote, a))) == a
    print(" ".join(map(shlex.quote, a)))
