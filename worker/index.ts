import { env } from "cloudflare:workers";
import { backUp } from "./backup.ts";
import { serveApi } from "./api.ts";
import { BATCHES, runChecks } from "./checks.ts";
import { addPress, forget, presses } from "./cant-pass.ts";
import { visitorOf } from "./limits.ts";
import { serveMcp } from "./mcp.ts";
import { addMiss } from "./misses.ts";
import { serveTile } from "./open-data.ts";
import { serveTable } from "./tables.ts";
import { addFault, addReport, recordFault } from "./visitors.ts";

const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

/** The files of the map are served before this runs. Only what is not a file arrives here. */
async function answer(request: Request): Promise<Response> {
	const url = new URL(request.url);
	const { pathname, searchParams } = url;
	if (pathname === "/mcp") {
		return serveMcp(request);
	}
	if (pathname.startsWith("/api/v1/")) {
		return serveApi(request, url);
	}
	if (pathname.startsWith("/data/v1/tiles/")) {
		return serveTile(request, pathname);
	}
	if (pathname.startsWith("/streets/")) {
		return serveTable(request, url);
	}
	if (pathname === "/api/report" && request.method === "POST") {
		return addReport(request);
	}
	if (pathname === "/api/fault" && request.method === "POST") {
		return addFault(request);
	}
	if (pathname === "/api/miss" && request.method === "POST") {
		return addMiss(request);
	}
	if (pathname === "/api/cant-pass" && (request.method === "POST" || request.method === "GET")) {
		return request.method === "POST" ? addPress(request) : presses(request, searchParams.get("town"));
	}
	const job = pathname === "/api/nightly/checks" ? "checks" : pathname === "/api/nightly/backup" ? "backup" : undefined;
	const asksHealth = pathname === "/api/health" && request.method === "GET";
	if (asksHealth || (job && request.method === "POST")) {
		// both read the database, whose free allowance is shared with the reports
		const { success } = await env.STATUS.limit({ key: visitorOf(request) });
		if (!success) {
			return Response.json({ error: "Too many requests" }, { status: 429, headers: { "Retry-After": "60" } });
		}
		return job ? nightly(job, Number(searchParams.get("batch") ?? 1)) : health();
	}
	return pathname.startsWith("/api/") ? json({ error: "Not found" }, 404) : new Response("Not found", { status: 404 });
}

/**
 * .github/workflows/nightly.yml asks for each job once a day. Anyone may ask, but a job runs only once a day.
 * The checks come in batches, each a request and a job of its own, because the free plan limits what one request may do.
 */
async function nightly(job: "checks" | "backup", batch: number): Promise<Response> {
	const batches = job === "checks" ? BATCHES : 1;
	if (!Number.isInteger(batch) || batch < 1 || batch > batches) {
		return json({ error: `There are ${batches} batches` }, 400);
	}
	const now = new Date().toISOString();
	const claimed = await env.REPORTS.prepare(
		"INSERT INTO checks (name, value, checked_at) VALUES (?1, ?2, ?3) ON CONFLICT DO UPDATE SET value = ?2, checked_at = ?3 WHERE value <> ?2",
	)
		.bind(job === "checks" ? `run checks ${batch}` : "run backup", now.slice(0, 10), now)
		.run();
	if (claimed.meta.changes) {
		await forget();
		await (job === "backup" ? backUp() : runChecks(batch));
	}
	const { results } = await env.REPORTS.prepare("SELECT name, value, problem FROM checks WHERE name NOT LIKE 'run %' ORDER BY name").all();
	// a source that is down is worth knowing; a backup that cannot be restored is a failure
	const ok = job === "checks" || results.some(({ name, value, problem }) => name === "backup" && value !== null && problem === null);
	return json({ ok, ran: claimed.meta.changes > 0, batches, results }, ok ? 200 : 500);
}

/** scripts/deploy.sh rolls back unless this says ok. It reads one row of each database, however large they grow. */
async function health(): Promise<Response> {
	const [reports, backups] = await Promise.all([
		env.REPORTS.prepare("SELECT EXISTS (SELECT 1 FROM checks) AS n").first("n"),
		env.BACKUPS.prepare("SELECT EXISTS (SELECT 1 FROM restore_test) AS n").first("n"),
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
