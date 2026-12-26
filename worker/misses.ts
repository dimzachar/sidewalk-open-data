import { env } from "cloudflare:workers";
import places from "./miss-places.json" with { type: "json" };
import { read, reply } from "./visitors.ts";

/** The places each kind may name. Only a name from these lists is ever stored, so no typed text can get in. */
const known = new Map([
	["town", new Set<string>(places.municipalities)],
	["search", new Set<string>([...places.towns, "greece"])], // "greece" is the start page, where no town is open,
	["route", new Set<string>(places.towns)],
]);

/** Add one to the day's total of what visitors looked for in vain. site/misses.js decides what counts. */
export const addMiss = (request: Request): Promise<Response> =>
	read(request, 1, async ({ kind, place }) => {
		if (typeof kind !== "string" || typeof place !== "string" || !known.get(kind)?.has(place)) {
			return reply("nothing", "Nothing to count.", 400);
		}
		// above the limit of all visitors together the total is only too low, which the page need not know
		if ((await env.ALL_WRITES.limit({ key: "miss" })).success) {
			await env.REPORTS.prepare("INSERT INTO misses (kind, place) VALUES (?1, ?2) ON CONFLICT DO UPDATE SET count = count + 1")
				.bind(kind, place)
				.run();
		}
		return new Response(null, { status: 204 });
	});
