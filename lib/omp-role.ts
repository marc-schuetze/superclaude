// omp extension for role sessions: the hooks a role's .claude/settings.json gives claude.
// Recall on every prompt (same `agent _recall` as claude/codex, fed the claude hook payload),
// sync detached at session end. Loaded by lib/omp_args.py with -e.
import { spawn, spawnSync } from "node:child_process";

export default function (pi: any): void {
	pi.on("before_agent_start", async (event: { prompt: string }) => {
		const r = spawnSync("agent", ["_recall"], {
			input: JSON.stringify({ prompt: event.prompt ?? "" }),
			encoding: "utf8",
			timeout: 30_000,
		});
		if (r.status !== 0 || !r.stdout?.trim()) return;
		try {
			const ctx = JSON.parse(r.stdout)?.hookSpecificOutput?.additionalContext;
			if (ctx) return { message: { customType: "sc-recall", content: ctx, display: false } };
		} catch {
			// recall printed no JSON: nothing to inject
		}
	});
	pi.on("session_shutdown", async () => {
		spawn("setsid", ["-f", "agent", "sync"], { stdio: "ignore", detached: true }).unref();
	});
}
