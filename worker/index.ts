import { env } from "cloudflare:workers";
import { backUp } from "./backup.ts";
import { runChecks } from "./checks.ts";
import { serveMcp } from "./mcp.ts";
import { addFault, addReport, recordFault } from "./visitors.ts";

const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

/** The files of the map are served before this runs. Only what is not a file arrives here. */
async function answer(request: Request): Promise<Response> {
	const { pathname } = new URL(request.url);
	if (pathname === "/mcp") {
		return serveMcp(request);
	}
	if (pathname === "/api/health" && request.method === "GET") {
		return health();
	}
	if (pathname === "/api/report" && request.method === "POST") {
		return addReport(request);
	}
	if (pathname === "/api/fault" && request.method === "POST") {
		return addFault(request);
	}
	const job = pathname === "/api/nightly/checks" ? "checks" : pathname === "/api/nightly/backup" ? "backup" : undefined;
	if (job && request.method === "POST") {
		return nightly(job);
	}
	return pathname.startsWith("/api/") ? json({ error: "Not found" }, 404) : new Response("Not found", { status: 404 });
}

/** .github/workflows/nightly.yml asks for each job once a day. Anyone may ask, but a job runs only once a day. */
async function nightly(job: "checks" | "backup"): Promise<Response> {
	const now = new Date().toISOString();
	const claimed = await env.REPORTS.prepare(
		"INSERT INTO checks (name, value, checked_at) VALUES (?1, ?2, ?3) ON CONFLICT DO UPDATE SET value = ?2, checked_at = ?3 WHERE value <> ?2",
	)
		.bind(`run ${job}`, now.slice(0, 10), now)
		.run();
	if (claimed.meta.changes) {
		await (job === "backup" ? backUp() : runChecks());
	}
	const { results } = await env.REPORTS.prepare("SELECT name, value, problem FROM checks WHERE name NOT LIKE 'run %' ORDER BY name").all();
	// a source that is down is worth knowing; a backup that cannot be restored is a failure
	const ok = job === "checks" || results.some(({ name, value, problem }) => name === "backup" && value !== null && problem === null);
	return json({ ok, ran: claimed.meta.changes > 0, results }, ok ? 200 : 500);
}

/** scripts/deploy.sh rolls back unless this says ok. */
async function health(): Promise<Response> {
	const [reports, backups] = await Promise.all([
		env.REPORTS.prepare("SELECT count(*) AS n FROM checks").first("n"),
		env.BACKUPS.prepare("SELECT count(*) AS n FROM restore_test").first("n"),
	]);
	const ok = reports !== null && backups !== null;
	return json({ ok, version: env.VERSION }, ok ? 200 : 503);
}

const describe = (error: unknown) => (error instanceof Error ? error.message : String(error));

export default {
	async fetch(request) {
		try {
			return await answer(request);
		} catch (error) {
			const place = new URL(request.url).pathname;
			console.error(JSON.stringify({ message: describe(error), place }));
			await recordFault("worker", describe(error), place).catch(() => undefined); // the log above still has it
			return json({ error: "Something went wrong. Please try again." }, 500);
		}
	},
} satisfies ExportedHandler;
