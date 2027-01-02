import { env } from "cloudflare:workers";
import { z } from "zod";
import { visitorOf } from "./limits.ts";
import { lookUpTown, narrowestStreets, streetsInArea } from "./mcp.ts";
import { readAskIndex, readIndex } from "./open-data.ts";

/**
 * Questions by a plain web address, for apps and sites that do not speak MCP. The answers are those of the MCP server.
 * Other people's programs rely on these addresses: never rename or remove a parameter or a field, and put a breaking change under /api/v2/.
 */
const GUIDE = "https://github.com/dimzachar/sidewalk-open-data/blob/master/docs/api.md";

const offset = z.coerce.number().int().min(0).default(0);
// a misspelt parameter is refused, because an answer without the limit that was meant would mislead
const NEAR = z.strictObject({
	lat: z.coerce.number().min(34).max(42),
	lon: z.coerce.number().min(19).max(30),
	radius_m: z.coerce.number().min(10).max(225).default(150), // as in worker/mcp.ts: more would not fit in the 10 ms
	narrower_than_m: z.coerce.number().positive().max(10).optional(),
	sidewalk: z.enum(["any", "missing"]).default("any"),
	language: z.enum(["en", "el"]).default("en"),
	offset,
	limit: z.coerce.number().int().min(1).max(100).default(30),
});
const NARROWEST = z.strictObject({
	town: z.string().min(1).max(40),
	part: z.enum(["sidewalk", "road", "street"]).default("sidewalk"),
	kind: z.enum(["surveyed", "study", "outline", "city_plan", "proposal"]).optional(),
	offset,
	limit: z.coerce.number().int().min(1).max(50).default(15),
});

const CORS = {
	"Access-Control-Allow-Origin": "*",
	"Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
	"Access-Control-Allow-Headers": "*",
	"Access-Control-Expose-Headers": "Retry-After",
	"Access-Control-Max-Age": "86400",
};
const tell = (body: object) => Response.json(body, { headers: { ...CORS, "Cache-Control": "public, max-age=3600" } });
const refuse = (status: number, error: string, more: object = {}, headers = {}) =>
	Response.json({ error, ...more, guide: GUIDE }, { status, headers: { ...CORS, "Cache-Control": "no-store", ...headers } });

type Conditions = Awaited<ReturnType<typeof streetsInArea>>["told"]["conditions"];
/** The terms of each town, with the address of its map where the tools only say how to find it. */
const withLinks = (conditions: Conditions, site: string) =>
	conditions.map(({ only_on_the_map, ...town }) => ({
		...town,
		...(only_on_the_map ? { only_on_the_map: { ...only_on_the_map, see: `${site}/${town.town}` } } : null),
	}));

async function near(asked: z.infer<typeof NEAR>): Promise<Response> {
	const [{ told, some }, { site }] = await Promise.all([streetsInArea(asked), readAskIndex()]);
	return tell({
		...told,
		...(told.conditions.length
			? null
			: {
					note: `No street in the dataset here. That is not a finding about the streets. ${site}/data/v1/index.json has the towns covered.`,
				}),
		conditions: withLinks(told.conditions, site),
		// with the line, so that an app can draw it. Its first point is what line_starts gives elsewhere
		stretches: told.stretches.map(({ line_starts: _, ...stretch }, i) => ({ ...stretch, line: some[i].line })),
	});
}

async function narrowest({ town: asked, ...wanted }: z.infer<typeof NARROWEST>): Promise<Response> {
	const { towns } = await readIndex();
	const found = await lookUpTown(asked, towns);
	if ("town" in found) {
		const { site } = await readAskIndex();
		const told = await narrowestStreets(found.town, wanted);
		return tell({
			town: found.town,
			total: 0,
			shown: 0,
			streets: [],
			...told,
			conditions: withLinks("conditions" in told ? told.conditions : [], site),
		});
	}
	if ("several" in found) {
		return refuse(400, `"${asked}" can mean several towns. Ask again with one of them.`, { towns: found.several });
	}
	return refuse(404, `There is no data for a town "${asked}". That is not a finding about its streets.`, {
		...("told" in found ? found.told : { towns: Object.keys(towns) }),
		note: undefined, // the words for an assistant
	});
}

async function checked<T>(schema: z.ZodType<T>, { searchParams }: URL, then: (asked: T) => Promise<Response>): Promise<Response> {
	const { success, data, error } = schema.safeParse(Object.fromEntries(searchParams));
	return success
		? then(data)
		: refuse(400, "The question could not be read.", { problems: error.issues.map(({ path, message }) => [...path, message].join(": ")) });
}

export async function serveApi(request: Request, url: URL): Promise<Response> {
	if (request.method === "OPTIONS") {
		return new Response(null, { status: 204, headers: CORS });
	}
	if (request.method !== "GET" && request.method !== "HEAD") {
		return refuse(405, "These addresses only answer GET.", {}, { Allow: "GET, HEAD, OPTIONS" });
	}
	// counted together with the questions to the MCP server, for a minute, and never stored
	const { success } = await env.ASKS.limit({ key: visitorOf(request) });
	if (!success) {
		return refuse(
			429,
			"Too many requests. Wait a minute, or read whole towns under /data/v1/towns/, which have no limit.",
			{},
			{ "Retry-After": "60" },
		);
	}
	switch (url.pathname) {
		case "/api/v1/near":
			return checked(NEAR, url, near);
		case "/api/v1/narrowest":
			return checked(NARROWEST, url, narrowest);
		default:
			return refuse(404, "There is no such address.", { addresses: ["/api/v1/near", "/api/v1/narrowest"] });
	}
}
