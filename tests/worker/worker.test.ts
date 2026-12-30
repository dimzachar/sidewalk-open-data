import { env, exports } from "cloudflare:workers";
import { applyD1Migrations } from "cloudflare:test";
import { afterEach, beforeAll, beforeEach, expect, inject, it, vi } from "vite-plus/test";
import { copyAndRestore } from "../../worker/backup.ts";
import { BATCHES, FREE_FETCHES, LAYERS, note, PAGES, runChecks } from "../../worker/checks.ts";
import { visitorOf } from "../../worker/limits.ts";
import { recordFault } from "../../worker/visitors.ts";
import ids from "../../worker/segment-ids.json" with { type: "json" };

const SITE = "https://map.example";
let visitor = 0;
const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
	exports.default.fetch(`${SITE}/api/${path}`, {
		method: "POST",
		headers: { Origin: SITE, "CF-Connecting-IP": `192.0.2.${visitor}`, "Content-Type": "application/json", ...headers },
		body: typeof body === "string" ? body : JSON.stringify(body),
	});
const good = { segment: ids[0], part: "left", width: 0.8, note: "Measured with a tape" };
const reports = async () => (await env.REPORTS.prepare("SELECT * FROM reports ORDER BY id").all()).results;
const schools = () => env.REPORTS.prepare("SELECT * FROM checks WHERE name = 'layer edu_poi_scholikes_monades'").first();
const checkAll = async () => {
	for (let batch = 1; batch <= BATCHES; batch += 1) {
		await runChecks(batch);
	}
};
const askBatch = async (batch: string) => {
	const response = await exports.default.fetch(`${SITE}/api/nightly/checks?batch=${batch}`, { method: "POST" });
	const body: { ran?: boolean; batches?: number } = await response.json();
	return [response.status, body.ran, body.batches];
};
const nightlyBackup = async () => {
	const response = await exports.default.fetch(`${SITE}/api/nightly/backup`, { method: "POST" });
	const body: { ran: boolean } = await response.json();
	return [response.status, body.ran];
};

const of = (address: string) => visitorOf(new Request(SITE, { headers: { "CF-Connecting-IP": address } }));
const health = async () => (await exports.default.fetch(`${SITE}/api/health`, { headers: { "CF-Connecting-IP": "203.0.113.1" } })).status;

beforeAll(async () => {
	await applyD1Migrations(env.REPORTS, inject("reports"));
	await applyD1Migrations(env.BACKUPS, inject("backups"));
});
beforeEach(async () => {
	visitor += 1; // each test is another visitor, so the limit per minute starts again
	await env.REPORTS.batch(
		["reports", "faults", "checks", "misses", "cant_pass", "cant_pass_days", "cant_pass_seen", "cant_pass_salt"].map((t) =>
			env.REPORTS.prepare(`DELETE FROM ${t}`),
		),
	);
	await env.BACKUPS.batch(["backups", "restore_test"].map((t) => env.BACKUPS.prepare(`DELETE FROM ${t}`)));
});
afterEach(() => vi.restoreAllMocks());

it("says it is healthy, and which version it is", async () => {
	const response = await exports.default.fetch(`${SITE}/api/health`);
	expect(response.status).toBe(200);
	expect(await response.json()).toEqual({ ok: true, version: env.VERSION });
});

it("saves a report", async () => {
	expect((await post("report", good)).status).toBe(201);
	expect(await reports()).toMatchObject([{ segment_id: ids[0], part: "left", width_m: 0.8, note: "Measured with a tape", status: "new" }]);
});

it.each([
	["an unknown stretch", { ...good, segment: "nowhere-0000" }],
	["an unknown part", { ...good, part: "roof" }],
	["an impossible width", { ...good, width: 900 }],
	["a width that is text", { ...good, width: "0.8" }],
	["nothing to go on", { ...good, width: null, note: "  " }],
	["something that is not JSON", "hello"],
	["a list", [good]],
])("refuses %s", async (_, body) => {
	expect((await post("report", body)).status).toBe(400);
	expect(await reports()).toEqual([]);
});

it("refuses other sites, long messages and floods", async () => {
	expect((await post("report", good, { Origin: "https://elsewhere.example" })).status).toBe(403);
	expect((await post("report", { ...good, note: "x".repeat(5000) })).status).toBe(413);
	const answers = await Promise.all(Array.from({ length: 14 }, async (_, i) => (await post("report", { ...good, width: i })).status));
	expect(answers).toContain(429);
	expect((await reports()).length).toBe(5);
});

it("keeps the same report once, and thanks for both", async () => {
	expect((await post("report", { ...good, width: null })).status).toBe(201);
	expect((await post("report", { ...good, width: null })).status).toBe(201);
	expect((await post("report", { ...good, part: "right" })).status).toBe(201);
	expect((await reports()).length).toBe(2);
});

it("counts one IPv6 connection as one visitor", () => {
	expect(of("2001:db8:0:7::1")).toBe(of("2001:0db8::7:a:b:c:d"));
	expect(of("2001:db8:0:7::1")).not.toBe(of("2001:db8:0:8::1"));
	expect(of("::1")).toBe("0:0:0:0::/64");
	expect(of("192.0.2.1")).toBe("192.0.2.1");
});

it("limits the paths that read the database without a message", async () => {
	const answers = await Promise.all(Array.from({ length: 35 }, health));
	expect(answers.filter((status) => status === 200).length).toBe(30);
	expect(answers.filter((status) => status === 429).length).toBe(5);
});

it("counts the same fault once a day", async () => {
	for (let i = 0; i < 3; i += 1) {
		expect((await post("fault", { message: "map broke", place: "index:1" })).status).toBe(204);
	}
	const { results } = await env.REPORTS.prepare("SELECT source, message, count FROM faults").all();
	expect(results).toEqual([{ source: "page", message: "map broke", count: 3 }]);
});

it("keeps room for the faults of the Worker when a page has sent many, and never more than the start of a long address", async () => {
	await env.REPORTS.prepare(
		`WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 50)
		 INSERT INTO faults (source, message, version) SELECT 'page', i, 'v' FROM n`,
	).run();
	await recordFault("worker", "broke", `/${"x".repeat(9000)}`);
	const { results } = await env.REPORTS.prepare("SELECT message, length(place) AS long FROM faults WHERE source = 'worker'").all();
	expect(results).toEqual([{ message: "broke", long: 200 }]);
});

it("notices a change in the municipality's data, but not in an outage", async () => {
	const layers = { count: 33, status: 200 };
	vi.spyOn(globalThis, "fetch").mockImplementation(
		async () => new Response(`<x numberOfFeatures="${layers.count}"/>`, { status: layers.status }),
	);
	await checkAll();
	expect(await schools()).toMatchObject({ value: "33 features", changed_at: null, failing_since: null });
	layers.status = 503;
	await checkAll();
	expect(await schools()).toMatchObject({ value: "33 features", changed_at: null, problem: "answered 503" });
	layers.status = 200;
	layers.count = 35;
	await checkAll();
	expect(await schools()).toMatchObject({ value: "35 features", previous: "33 features", failing_since: null, problem: null });
	expect((await schools())?.changed_at).not.toBeNull();
	const { results } = await env.REPORTS.prepare("SELECT name FROM checks").all();
	expect(results.length).toBe(LAYERS.length + 3 + Object.keys(PAGES).length);
});

it("never passes the free plan's requests in one batch, even when every site redirects without end", async () => {
	const fetched = vi.spyOn(globalThis, "fetch").mockImplementation(async () => Response.redirect("https://elsewhere.example/", 302));
	for (let batch = 1; batch <= BATCHES; batch += 1) {
		fetched.mockClear();
		await runChecks(batch);
		expect(fetched.mock.calls.length).toBeLessThanOrEqual(FREE_FETCHES);
	}
	expect(await schools()).toMatchObject({ value: null, problem: "redirected more than 4 times" });
});

it("follows a redirect, says who is asking, and asks the European catalogue whether a dataset is there", async () => {
	const fetched = vi
		.spyOn(globalThis, "fetch")
		.mockImplementation(async (url) =>
			String(url).endsWith("/moved")
				? new Response('<x numberOfFeatures="33"/>')
				: new Response(null, { status: 301, headers: { Location: "/moved" } }),
		);
	await checkAll();
	expect(await schools()).toMatchObject({ value: "33 features", problem: null });
	const asked = fetched.mock.calls.map(([url]) => String(url));
	expect(asked.filter((url) => url.startsWith("https://data.europa.eu/data/"))).toEqual([]);
	expect(asked.some((url) => url.startsWith("https://data.europa.eu/api/hub/search/datasets/"))).toBe(true);
	for (const [, options] of fetched.mock.calls) {
		const headers = new Headers(options?.headers);
		expect(headers.get("User-Agent")).toContain("automated nightly check");
		expect(headers.get("Accept")).toBe("*/*");
	}
});

it("does not call a source an outage when no program can open it", async () => {
	vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response("", { status: 526 }));
	await checkAll();
	expect(await env.REPORTS.prepare("SELECT * FROM checks WHERE name = 'page Peristeri streets layer'").first()).toMatchObject({
		value: "can't be checked automatically: its server leaves out a certificate",
		failing_since: null,
		problem: null,
	});
});

it("runs each batch of checks once a day, and refuses one that does not exist", async () => {
	vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response('<x numberOfFeatures="1"/>'));

	expect(await askBatch("1")).toEqual([200, true, BATCHES]);
	expect(await askBatch("1")).toEqual([200, false, BATCHES]);
	expect(await askBatch(String(BATCHES))).toEqual([200, true, BATCHES]);
	for (const wrong of ["0", "1.5", "x", String(BATCHES + 1)]) {
		expect((await askBatch(wrong))[0]).toBe(400);
	}
});

it("backs up every report and proves that the copy can be restored", async () => {
	const insert = env.REPORTS.prepare("INSERT INTO reports (segment_id, part, width_m, note, version) VALUES (?, 'road', ?, ?, 'v')");
	await env.REPORTS.batch(
		Array.from({ length: 1201 }, (_, i) => insert.bind(ids[i % ids.length], i % 2 ? i / 100 : null, `Πλαστήρα "${i}" \\ '`)),
	);
	expect(await copyAndRestore()).toBe("restored and compared");
	const { results } = await env.BACKUPS.prepare("SELECT part, rows FROM backups ORDER BY part").all();
	expect(results.map((r) => r.rows)).toEqual([500, 500, 201]);
	expect((await env.BACKUPS.prepare("SELECT * FROM restore_test ORDER BY id").all()).results).toEqual(await reports());
});

it("keeps old backups until the new one restores, and reports the failure", async () => {
	await env.BACKUPS.prepare("INSERT INTO backups VALUES ('2020-01-01', 0, 0, '', '[]')").run();
	const digest = vi.spyOn(crypto.subtle, "digest").mockImplementation(async () => crypto.getRandomValues(new Uint8Array(32)).buffer);
	await post("report", good);
	await note("backup", copyAndRestore);
	expect(await env.REPORTS.prepare("SELECT problem FROM checks WHERE name = 'backup'").first("problem")).toContain("differs");
	expect(await env.BACKUPS.prepare("SELECT count(*) AS n FROM backups WHERE day = '2020-01-01'").first("n")).toBe(1);
	digest.mockRestore();
	await copyAndRestore();
	expect(await env.BACKUPS.prepare("SELECT count(*) AS n FROM backups WHERE day = '2020-01-01'").first("n")).toBe(0);
});

it("runs each nightly job once a day, and says so when the backup fails", async () => {
	expect(await nightlyBackup()).toEqual([200, true]);
	expect(await nightlyBackup()).toEqual([200, false]);
	await env.REPORTS.prepare("UPDATE checks SET value = '2020-01-01' WHERE name = 'run backup'").run();
	await post("report", good);
	vi.spyOn(crypto.subtle, "digest").mockImplementation(async () => crypto.getRandomValues(new Uint8Array(32)).buffer);
	expect(await nightlyBackup()).toEqual([500, true]);
	expect(await nightlyBackup()).toEqual([500, false]);
});

it("adds up what visitors look for in vain, one total a day for each place", async () => {
	for (const body of [
		{ kind: "town", place: "kavala" },
		{ kind: "town", place: "kavala" },
		{ kind: "search", place: "athens" },
		{ kind: "route", place: "athens" },
	]) {
		expect((await post("miss", body)).status).toBe(204);
	}
	const { results } = await env.REPORTS.prepare("SELECT * FROM misses ORDER BY kind, place").all();
	const day = new Date().toISOString().slice(0, 10);
	expect(results).toEqual([
		{ day, kind: "route", place: "athens", count: 1 },
		{ day, kind: "search", place: "athens", count: 1 },
		{ day, kind: "town", place: "kavala", count: 2 },
	]);
});

it.each([
	["typed text", { kind: "search", place: "Ermou 12" }],
	["a town of the map as a missing one", { kind: "town", place: "athens" }],
	["a kind that does not exist", { kind: "visitor", place: "athens" }],
	["a place that is not text", { kind: "town", place: ["kavala"] }],
	["nothing", {}],
])("never counts %s", async (_, body) => {
	expect((await post("miss", body)).status).toBe(400);
	expect(await env.REPORTS.prepare("SELECT count(*) AS n FROM misses").first("n")).toBe(0);
});

it("counts nothing for other sites, and only ten a minute for one visitor", async () => {
	const miss = { kind: "town", place: "kavala" };
	expect((await post("miss", miss, { Origin: "https://elsewhere.example" })).status).toBe(403);
	const answers = await Promise.all(Array.from({ length: 14 }, async () => (await post("miss", miss)).status));
	expect(answers.filter((status) => status === 204).length).toBe(10);
	expect(await env.REPORTS.prepare("SELECT count FROM misses").first("count")).toBe(10);
});

// last, because the Worker remembers for the rest of the day that it is full
it("stops at the daily number of reports and faults", async () => {
	await env.REPORTS.prepare(
		`WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 300)
		 INSERT INTO reports (segment_id, part, note, version) SELECT 'x', 'road', i, 'v' FROM n`,
	).run();
	const answer = await post("report", good);
	expect(answer.status).toBe(429);
	expect(await answer.json()).toMatchObject({ code: "today" });
	expect((await reports()).length).toBe(300);
	await env.REPORTS.prepare(
		`WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 50)
		 INSERT INTO faults (source, message, version) SELECT 'page', i, 'v' FROM n`,
	).run();
	expect((await post("fault", { message: "one more" })).status).toBe(204);
	expect(await env.REPORTS.prepare("SELECT count(*) AS n FROM faults").first("n")).toBe(50);
});
