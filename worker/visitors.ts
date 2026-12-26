import { env } from "cloudflare:workers";
import segmentIds from "./segment-ids.json" with { type: "json" };

const known = new Set<string>(segmentIds);
const PARTS = new Set(["road", "left", "right", "other"]);
const REPORTS_A_DAY = 300;
const FAULTS_A_DAY = 200;
const MAX_BYTES = 4000;

/** The map shows the text `refused.<code>` from site/text.json, in the language of the visitor. */
const reply = (code: string, error: string, status: number) => Response.json({ code, error }, { status });
const clean = (value: unknown, length: number) =>
	typeof value === "string"
		? value
				.replaceAll(/\p{Cc}+/gu, " ")
				.trim()
				.slice(0, length)
		: "";

/** What a page of this site can send. Nothing in it is trusted yet. */
interface Message {
	segment?: unknown;
	part?: unknown;
	width?: unknown;
	note?: unknown;
	message?: unknown;
	place?: unknown;
}

/** Hand the message on to `save`, or say why it is refused. */
async function read(request: Request, save: (body: Message) => Promise<Response>): Promise<Response> {
	if (request.headers.get("Origin") !== new URL(request.url).origin) {
		return reply("elsewhere", "Only the map itself can send this.", 403);
	}
	if (Number(request.headers.get("Content-Length") ?? MAX_BYTES + 1) > MAX_BYTES) {
		return reply("long", "That is too long.", 413);
	}
	// the visitor's address is only counted for a minute, never stored
	const { success } = await env.WRITES.limit({ key: request.headers.get("CF-Connecting-IP") ?? "unknown" });
	if (!success) {
		return reply("minute", "Too many messages. Please wait a minute.", 429);
	}
	const body: unknown = await request.json().catch(() => null);
	return typeof body === "object" && body !== null && !Array.isArray(body)
		? save(body)
		: reply("unreadable", "That could not be read.", 400);
}

export const addReport = (request: Request): Promise<Response> => read(request, saveReport);
export const addFault = (request: Request): Promise<Response> => read(request, saveFault);

async function saveReport(body: Message): Promise<Response> {
	const segment = clean(body.segment, 20);
	const part = clean(body.part, 10);
	const note = clean(body.note, 500);
	const width = body.width ?? null;
	if (!known.has(segment)) {
		return reply("street", "Pick a street first.", 400);
	}
	if (!PARTS.has(part)) {
		return reply("part", "Say which width is wrong.", 400);
	}
	if (width !== null && (typeof width !== "number" || !(width >= 0 && width <= 60))) {
		return reply("width", "The width must be between 0 and 60 m.", 400);
	}
	if (width === null && !note) {
		return reply("empty", "Give the right width or a note.", 400);
	}
	const added = await env.REPORTS.prepare(
		`INSERT INTO reports (segment_id, part, width_m, note, version) SELECT ?1, ?2, ?3, ?4, ?5
		 WHERE (SELECT count(*) FROM reports WHERE created_at >= date('now')) < ?6`,
	)
		.bind(segment, part, width, note, env.VERSION, REPORTS_A_DAY)
		.run();
	return added.meta.changes
		? Response.json({ ok: true }, { status: 201 })
		: reply("today", "Too many reports today. Please try again tomorrow.", 429);
}

async function saveFault(body: Message): Promise<Response> {
	const message = clean(body.message, 300);
	if (!message) {
		return reply("nothing", "Nothing to record.", 400);
	}
	await recordFault("page", message, clean(body.place, 200));
	return new Response(null, { status: 204 });
}

export async function recordFault(source: "page" | "worker", message: string, place: string): Promise<void> {
	await env.REPORTS.prepare(
		`INSERT INTO faults (source, message, place, version) SELECT ?1, ?2, ?3, ?4
		 WHERE (SELECT count(*) FROM faults WHERE day = date('now')) < ?5
		 ON CONFLICT DO UPDATE SET count = count + 1, last_at = excluded.last_at`,
	)
		.bind(source, message.slice(0, 300), place, env.VERSION, FAULTS_A_DAY)
		.run();
}
