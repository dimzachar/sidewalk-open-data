import { env } from "cloudflare:workers";
import { backUp } from "./backup.ts";
import { runChecks } from "./checks.ts";
import { addFault, addReport, recordFault } from "./visitors.ts";

const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

/** The files of the map are served before this runs. Only what is not a file arrives here. */
async function answer(request: Request): Promise<Response> {
	const { pathname } = new URL(request.url);
	if (pathname === "/api/health" && request.method === "GET") {
		return health();
	}
	if (pathname === "/api/report" && request.method === "POST") {
		return addReport(request);
	}
	if (pathname === "/api/fault" && request.method === "POST") {
		return addFault(request);
	}
	return pathname.startsWith("/api/") ? json({ error: "Not found" }, 404) : new Response("Not found", { status: 404 });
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
	async scheduled(controller) {
		const job = controller.cron === "37 3 * * *" ? backUp : runChecks;
		try {
			await job();
		} catch (error) {
			console.error(JSON.stringify({ message: describe(error), place: controller.cron }));
			await recordFault("worker", describe(error), `schedule ${controller.cron}`);
			throw error;
		}
	},
} satisfies ExportedHandler;
