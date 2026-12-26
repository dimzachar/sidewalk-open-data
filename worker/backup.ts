import { env } from "cloudflare:workers";
import { note } from "./checks.ts";

const COLUMNS = "id, created_at, segment_id, part, width_m, note, version, status, answer";
const PART_ROWS = 500;
const KEEP_DAYS = 30;

async function sha256(text: string): Promise<string> {
	return new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text))).toHex();
}

/** Every row of a table as JSON, in parts of at most PART_ROWS. SQL does the work, because a free Worker has little time of its own. */
async function parts(db: D1Database, table: "reports" | "restore_test"): Promise<Array<{ rows: number; body: string }>> {
	const found: Array<{ rows: number; body: string }> = [];
	let after = 0;
	for (;;) {
		const part = await db
			.prepare(
				`SELECT count(*) AS rows, max(id) AS last,
					json_group_array(json_array(${COLUMNS})) AS body FROM (SELECT * FROM ${table} WHERE id > ? ORDER BY id LIMIT ${PART_ROWS})`,
			)
			.bind(after)
			.first<{ rows: number; last: number; body: string }>();
		if (!part?.rows) {
			return found;
		}
		found.push({ rows: part.rows, body: part.body });
		after = part.last;
	}
}

/** Copy the reports, restore the stored copy into an empty table, and compare it with what was copied. */
export async function copyAndRestore(): Promise<string> {
	const day = new Date().toISOString().slice(0, 10);
	const source = await parts(env.REPORTS, "reports");
	const sums = await Promise.all(source.map(({ body }) => sha256(body)));
	const save = env.BACKUPS.prepare("INSERT INTO backups (day, part, rows, sha256, body) VALUES (?, ?, ?, ?, ?)");
	await env.BACKUPS.batch([
		env.BACKUPS.prepare("DELETE FROM backups WHERE day = ?").bind(day),
		...source.map(({ rows, body }, i) => save.bind(day, i, rows, sums[i], body)),
	]);
	await env.BACKUPS.batch([
		env.BACKUPS.prepare("DELETE FROM restore_test"),
		env.BACKUPS.prepare(
			`INSERT INTO restore_test (${COLUMNS})
			 SELECT ${COLUMNS.split(", ")
					.map((_, i) => `r.value ->> ${i}`)
					.join(", ")} FROM backups b, json_each(b.body) r WHERE b.day = ?`,
		).bind(day),
	]);
	const restored = await Promise.all((await parts(env.BACKUPS, "restore_test")).map(({ body }) => sha256(body)));
	if (restored.length !== sums.length || restored.some((sum, i) => sum !== sums[i])) {
		throw new Error("the restored copy differs from the reports");
	}
	// old copies go only after the new one has proved itself
	await env.BACKUPS.prepare("DELETE FROM backups WHERE day < date(?, ?)").bind(day, `-${KEEP_DAYS} days`).run();
	return "restored and compared";
}

export async function backUp(): Promise<void> {
	await note("backup", copyAndRestore);
}
