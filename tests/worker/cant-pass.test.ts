import { env, exports } from "cloudflare:workers";
import { applyD1Migrations } from "cloudflare:test";
import { beforeAll, beforeEach, expect, inject, it } from "vite-plus/test";

const SITE = "https://map.example";
const address = (n: number) => `10.9.${n >> 8}.${n & 255}`;
const press = async (from: string, body: unknown, origin = SITE) => {
	const response = await exports.default.fetch(`${SITE}/api/cant-pass`, {
		method: "POST",
		headers: { Origin: origin, "CF-Connecting-IP": from, "Content-Type": "application/json" },
		body: JSON.stringify(body),
	});
	return [response.status, await response.json()];
};
const read = async (town: string) =>
	(await exports.default.fetch(`${SITE}/api/cant-pass?town=${town}`, { headers: { "CF-Connecting-IP": "10.8.0.1" } })).json();
const rows = async (table: string) => (await env.REPORTS.prepare(`SELECT * FROM ${table}`).all()).results;
const names = async (town: string) =>
	Object.entries(await (await env.ASSETS.fetch(`https://assets.local/cant-pass/names/${town}.json`)).json<Record<string, Array<string>>>());
const today = new Date().toISOString().slice(0, 10);
const street = { town: "athens", street: "Ακαδημίας", spot: "" };
const already = (count: number) =>
	env.REPORTS.prepare("INSERT INTO cant_pass VALUES ('athens', 'Ακαδημίας', '', ?, '2026-12-27')").bind(count).run();

const onDay = (count: number, day: string) =>
	env.REPORTS.prepare(`INSERT INTO cant_pass_days VALUES (date('now', ?), 'athens', 'Ακαδημίας', '', ?)`).bind(day, count).run();

beforeAll(async () => applyD1Migrations(env.REPORTS, inject("reports")));
beforeEach(async () => {
	await env.REPORTS.batch(
		["cant_pass", "cant_pass_days", "cant_pass_seen", "cant_pass_salt"].map((t) => env.REPORTS.prepare(`DELETE FROM ${t}`)),
	);
});

it("counts a connection once a day for a street, and keeps no address", async () => {
	expect(await press(address(1), street)).toEqual([201, { n: null, since: today }]);
	expect(await press(address(1), street)).toMatchObject([409, { code: "again" }]);
	expect(await press(address(2), street)).toMatchObject([201, {}]);
	expect(await rows("cant_pass")).toEqual([{ ...street, count: 2, since: today }]);
	expect(await rows("cant_pass_days")).toEqual([{ ...street, count: 2, day: today }]);
	const seen = await rows("cant_pass_seen");
	expect(new Set(seen.map(({ who }) => who)).size).toBe(2);
	expect(JSON.stringify(seen)).not.toContain("10.9.");
});

it("counts the many addresses of one IPv6 connection as one", async () => {
	expect(await press("2001:db8:7:1::1", street)).toMatchObject([201, {}]);
	for (const other of ["2001:db8:7:1::2", "2001:db8:7:2::1", "2001:db8:7:ff00::1"]) {
		expect(await press(other, street)).toMatchObject([409, { code: "again" }]);
	}
	expect(await press("2001:db8:8:1::1", street)).toMatchObject([201, {}]);
	expect(await rows("cant_pass")).toMatchObject([{ count: 2 }]);
});

it("gives a number out only from 10 presses on", async () => {
	await already(8);
	expect(await press(address(3), street)).toEqual([201, { n: null, since: "2026-12-27" }]);
	expect(await read("athens")).toEqual([]);
	expect(await press(address(4), street)).toEqual([201, { n: 10, since: "2026-12-27" }]);
	expect(await read("athens")).toEqual([["Ακαδημίας", "", 10, "2026-12-27"]]);
	expect(await read("patras")).toEqual([]);
	expect(await read("nowhere")).toHaveProperty("error");
});

it("forgets who pressed after the day, and counts the connection again", async () => {
	await press(address(5), street);
	const before = await rows("cant_pass_seen");
	for (const t of ["cant_pass_seen", "cant_pass_salt"]) {
		await env.REPORTS.prepare(`UPDATE ${t} SET day = date('now', '-1 day')`).run();
	}
	expect(await press(address(5), street)).toMatchObject([201, {}]);
	const after = await rows("cant_pass_seen");
	expect(after).toHaveLength(1);
	expect(after[0].who).not.toBe(before[0].who);
	expect(await rows("cant_pass_salt")).toHaveLength(1);
	// the nightly job does the same when nobody presses
	for (const t of ["cant_pass_seen", "cant_pass_salt"]) {
		await env.REPORTS.prepare(`UPDATE ${t} SET day = date('now', '-1 day')`).run();
	}
	await env.REPORTS.prepare("DELETE FROM checks").run();
	await exports.default.fetch(`${SITE}/api/nightly/backup`, { method: "POST" });
	expect([await rows("cant_pass_seen"), await rows("cant_pass_salt")]).toEqual([[], []]);
	expect(await rows("cant_pass")).toMatchObject([{ count: 2 }]);
});

it("forgets who pressed on an earlier day when somebody only opens a street", async () => {
	await press(address(9), street);
	for (const t of ["cant_pass_seen", "cant_pass_salt"]) {
		await env.REPORTS.prepare(`UPDATE ${t} SET day = date('now', '-1 day')`).run();
	}
	await read("athens");
	expect([await rows("cant_pass_seen"), await rows("cant_pass_salt")]).toEqual([[], []]);
	expect(await rows("cant_pass")).toMatchObject([{ count: 1 }]);
});

it("makes every code of a day with the same random number", async () => {
	await Promise.all([11, 12, 13].map(async (n) => press(address(n), street)));
	const [{ salt }, ...others] = await rows("cant_pass_salt");
	expect(others).toEqual([]);
	expect(salt).toMatch(/^[0-9a-f]{64}$/);
	expect(await press(address(12), street)).toMatchObject([409, { code: "again" }]);
	expect(await rows("cant_pass_salt")).toMatchObject([{ salt }]);
});

it("takes 20 streets a day from one connection", async () => {
	await press(address(6), street);
	const [{ who }] = await rows("cant_pass_seen");
	await env.REPORTS.batch(
		Array.from({ length: 19 }, (_, i) =>
			env.REPORTS.prepare("INSERT INTO cant_pass_seen (who, town, street, spot) VALUES (?, 'lamia', ?, '')").bind(who, `${i}`),
		),
	);
	const [name] = (await names("lamia")).find(([, spots]) => !spots.length) ?? [];
	expect(await press(address(6), { town: "lamia", street: name, spot: "" })).toMatchObject([409, {}]);
	expect(await press(address(7), { town: "lamia", street: name, spot: "" })).toMatchObject([201, {}]);
});

it("counts at most 50 presses a day for one street, and says so to those who come later", async () => {
	await already(90);
	await onDay(80, "-1 day"); // another day says nothing about this one
	await onDay(49, "+0 days");
	expect(await press(address(40), street)).toMatchObject([201, { n: 91 }]);
	expect(await press(address(41), street)).toMatchObject([429, { code: "full" }]);
	expect(await press(address(40), street)).toMatchObject([409, { code: "again" }]);
	expect(await rows("cant_pass")).toMatchObject([{ count: 91 }]);
	// a refused press uses up nothing: the connection can press for other streets
	expect(await rows("cant_pass_seen")).toHaveLength(1);
	const [name] = (await names("lamia")).find(([, spots]) => !spots.length) ?? [];
	expect(await press(address(41), { town: "lamia", street: name, spot: "" })).toMatchObject([201, {}]);
});

it("counts only streets of the map, and tells those with the same name apart", async () => {
	const [name, spots] = (await names("delta")).find(([, s]) => s.length > 1) ?? ["", []];
	for (const body of [
		{ ...street, street: "Nowhere" },
		{ ...street, street: "constructor" },
		{ ...street, town: "../athens" },
		{ ...street, spot: "1,1" },
		{ town: "delta", street: name, spot: "" },
		{ town: "athens" },
	]) {
		// each from another address, because a refusal also counts towards the minute
		expect((await press(address(100 + Math.floor(Math.random() * 9999)), body))[0]).toBe(400);
	}
	for (const [i, spot] of spots.entries()) {
		expect((await press(address(20 + i), { town: "delta", street: name, spot }))[0]).toBe(201);
	}
	expect(await rows("cant_pass")).toHaveLength(spots.length);
	expect((await press(address(8), street, "https://elsewhere.example"))[0]).toBe(403);
});

it("moves the presses under an old name of a street to its name now, once", async () => {
	const was = "Kύκνων"; // with a Latin K, as the data had it
	const now = { town: "kastoria", street: "Κύκνων", spot: "" };
	await env.REPORTS.batch([
		env.REPORTS.prepare("INSERT INTO cant_pass VALUES ('kastoria', ?, '', 6, '2026-12-27'), ('kastoria', ?, '', 5, '2026-12-29')").bind(
			was,
			now.street,
		),
		env.REPORTS.prepare("INSERT INTO cant_pass VALUES ('veria', 'Mυτιλήνης', '', 2, '2026-12-28')"),
		env.REPORTS.prepare("INSERT INTO cant_pass VALUES ('athens', ?, '', 3, '2026-12-28')").bind(was), // an old name counts only in its town
		env.REPORTS.prepare(
			"INSERT INTO cant_pass_days VALUES ('2026-12-29', 'kastoria', ?, '', 6), ('2026-12-29', 'kastoria', ?, '', 5)",
		).bind(was, now.street),
	]);
	for (let night = 0; night < 2; night++) {
		await env.REPORTS.prepare("DELETE FROM checks").run();
		await exports.default.fetch(`${SITE}/api/nightly/backup`, { method: "POST" });
		expect(new Set(await rows("cant_pass"))).toEqual(
			new Set([
				{ ...now, count: 11, since: "2026-12-27" },
				{ town: "veria", street: "Μυτιλήνης", spot: "", count: 2, since: "2026-12-28" },
				{ town: "athens", street: was, spot: "", count: 3, since: "2026-12-28" },
			]),
		);
		expect(await rows("cant_pass_days")).toEqual([{ ...now, day: "2026-12-29", count: 11 }]);
	}
	// a page that was open before, or is kept on a phone, still sends the old name
	expect(await press(address(50), { ...now, street: was })).toMatchObject([201, { n: 12 }]);
	expect(await press(address(50), now)).toMatchObject([409, { code: "again" }]);
});
