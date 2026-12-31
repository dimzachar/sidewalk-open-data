import { env } from "cloudflare:workers";
import { visitorOf } from "./limits.ts";
import places from "./miss-places.json" with { type: "json" };
import { read, reply } from "./visitors.ts";

/** Below this the number is not given out, because a few presses prove nothing. The page says so (LEAST in site/cant-pass.js). */
const LEAST = 10;
/** So many streets one connection can press in a day. */
const STREETS_A_DAY = 20;
/** So many presses one street can get in a day from all connections together, so that a flood cannot carry a number far. Presses at the same moment can pass it by a few. */
const PRESSES_A_DAY = 50;
/**
 * A home connection often gets 256 blocks of 2^64 addresses and a rented server or a tunnel 65,536, all with the same first three groups.
 * Each block would count as a connection of its own, so a press looks at those three groups only. Neighbours can share them, as many phones share one IPv4 address.
 */
const GROUPS = 3;
const towns = new Set<string>(places.towns);

/** The streets of a town by name, each with the spots that tell streets of the same name apart (scripts/build_cant_pass.py). */
async function streets(town: string): Promise<Map<string, Array<string>>> {
	const file = await env.ASSETS.fetch(`https://assets.local/cant-pass/names/${town}.json`);
	return new Map(Object.entries(await file.json<Record<string, Array<string>>>()));
}

/** Yesterday's codes and salt go, so that nobody can tell any more which connection pressed. The nightly job asks for it, and so does whoever opens or presses a street. */
const old = () => ["cant_pass_seen", "cant_pass_salt"].map((table) => env.REPORTS.prepare(`DELETE FROM ${table} WHERE day < date('now')`));
export const forget = () => env.REPORTS.batch([...old(), ...moved()]);

/** The old names of streets whose name was corrected in the data (data/renamed_streets.csv): {town: {old: new}}. A page from before still sends the old one. */
const renamed = new Map(Object.entries(places.renamed).map(([town, names]) => [town, new Map(Object.entries(names))]));
/** The rows of a table with an old name, each looked up by its key. */
const from = (table: string) => `FROM json_each(?1) r CROSS JOIN ${table} p ON p.town = r.value ->> 0 AND p.street = r.value ->> 1`;
/** The presses under an old name go to the new one, once: afterwards no row has the old name. The version from before may still add some while a new one goes online, so the nightly job does it, and not a migration. */
function moved() {
	const names = JSON.stringify([...renamed].flatMap(([town, all]) => [...all].map(([was, is]) => [town, was, is])));
	return [
		`INSERT INTO cant_pass (town, street, spot, count, since) SELECT p.town, r.value ->> 2, p.spot, sum(p.count), min(p.since) ${from("cant_pass")}
		 WHERE true GROUP BY 1, 2, 3 ON CONFLICT DO UPDATE SET count = count + excluded.count, since = min(since, excluded.since)`,
		`INSERT INTO cant_pass_days (day, town, street, spot, count) SELECT p.day, p.town, r.value ->> 2, p.spot, sum(p.count) ${from("cant_pass_days")}
		 WHERE true GROUP BY 1, 2, 3, 4 ON CONFLICT DO UPDATE SET count = count + excluded.count`,
		...["cant_pass", "cant_pass_days"].map(
			(table) => `DELETE FROM ${table} WHERE (town, street) IN (SELECT value ->> 0, value ->> 1 FROM json_each(?1))`,
		),
	].map((sql) => env.REPORTS.prepare(sql).bind(names));
}

/** A code for the connection that holds for today only. The address itself is never stored. */
async function codeOf(request: Request): Promise<string> {
	const fresh = crypto.getRandomValues(new Uint8Array(32)).toHex();
	// the first one of the day stays. Asking for it by itself could find none, when a new day begins in between
	const answers = await env.REPORTS.batch<{ salt: string }>([
		...old(),
		env.REPORTS.prepare("INSERT INTO cant_pass_salt (salt) VALUES (?) ON CONFLICT DO UPDATE SET salt = salt RETURNING salt").bind(fresh),
	]);
	const [{ salt }] = answers[2].results;
	const text = new TextEncoder().encode(`${salt} ${visitorOf(request, GROUPS)}`);
	return new Uint8Array(await crypto.subtle.digest("SHA-256", text)).toHex();
}

/** Count one press for a street: at most one a day from each connection. */
export const addPress = (request: Request): Promise<Response> =>
	read(request, 2, async ({ town, street: sent, spot }) => {
		if (typeof town !== "string" || typeof sent !== "string" || typeof spot !== "string" || !towns.has(town)) {
			return reply("street", "Pick a street first.", 400);
		}
		const street = renamed.get(town)?.get(sent) ?? sent;
		const spots = (await streets(town)).get(street);
		if (!spots || !(spots.length ? spots.includes(spot) : spot === "")) {
			return reply("street", "Pick a street first.", 400);
		}
		if (!(await env.ALL_WRITES.limit({ key: "cant-pass" })).success) {
			return reply("minute", "Too many messages. Please wait a minute.", 429);
		}
		const who = await codeOf(request);
		const seen = await env.REPORTS.prepare(
			`INSERT INTO cant_pass_seen (who, town, street, spot) SELECT ?1, ?2, ?3, ?4
			 WHERE (SELECT count(*) FROM cant_pass_seen WHERE day = date('now') AND who = ?1) < ?5
			 AND NOT EXISTS (SELECT 1 FROM cant_pass_days WHERE day = date('now') AND town = ?2 AND street = ?3 AND spot = ?4 AND count >= ?6)
			 ON CONFLICT DO NOTHING`,
		)
			.bind(who, town, street, spot, STREETS_A_DAY, PRESSES_A_DAY)
			.run();
		if (!seen.meta.changes) {
			const full = await env.REPORTS.prepare(
				`SELECT 1 FROM cant_pass_days WHERE day = date('now') AND town = ?2 AND street = ?3 AND spot = ?4 AND count >= ?5
				 AND NOT EXISTS (SELECT 1 FROM cant_pass_seen WHERE day = date('now') AND who = ?1 AND town = ?2 AND street = ?3 AND spot = ?4)`,
			)
				.bind(who, town, street, spot, PRESSES_A_DAY)
				.first();
			if (full) {
				return reply("full", "This street has all the presses that are counted in a day. Please try again tomorrow.", 429);
			}
			return reply("again", "This connection has already pressed today.", 409);
		}
		const [total] = await env.REPORTS.batch<{ count: number; since: string }>(
			["cant_pass", "cant_pass_days"].map((table) =>
				env.REPORTS.prepare(
					`INSERT INTO ${table} (town, street, spot) VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET count = count + 1 RETURNING *`,
				).bind(town, street, spot),
			),
		);
		const { count, since } = total.results[0];
		return Response.json({ n: count < LEAST ? null : count, since }, { status: 201 });
	});

/** The streets of a town with enough presses, the most pressed first: [name, spot, presses, first day]. */
export async function presses(request: Request, town: string | null): Promise<Response> {
	if (!town || !towns.has(town)) {
		return Response.json({ error: "No such town" }, { status: 400 });
	}
	if (!(await env.STATUS.limit({ key: `cant-pass ${visitorOf(request)}` })).success) {
		return Response.json({ error: "Too many requests" }, { status: 429, headers: { "Retry-After": "60" } });
	}
	const answers = await env.REPORTS.batch<{ street: string; spot: string; count: number; since: string }>([
		...old(), // so that yesterday's codes go on a day without the nightly job too
		env.REPORTS.prepare(
			"SELECT street, spot, count, since FROM cant_pass WHERE town = ? AND count >= ? ORDER BY count DESC, street, spot LIMIT 1000",
		).bind(town, LEAST),
	]);
	const { results } = answers[2];
	return Response.json(
		results.map(({ street, spot, count, since }) => [street, spot, count, since]),
		{ headers: { "Cache-Control": "max-age=300" } },
	);
}
