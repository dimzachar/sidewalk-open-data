import { env, exports } from "cloudflare:workers";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { beforeEach, describe, expect, it } from "vite-plus/test";
import type { Stretch } from "../../worker/open-data.ts";

const SITE = "https://map.example";
const POINT = "lat=37.9868&lon=23.7343"; // Exarcheia in Athens
let visitor = 0;
beforeEach(() => {
	visitor += 1;
});

const send = (address: string | URL | Request, init?: RequestInit) => {
	const asked = new Request(address, init);
	asked.headers.set("CF-Connecting-IP", `203.0.113.${visitor}`);
	return exports.default.fetch(asked);
};
const get = (path: string, init?: RequestInit) => send(`${SITE}/api/v1/${path}`, init);

interface Told {
	error: string;
	problems: Array<string>;
	towns: Array<string>;
	note?: string;
	not_on_the_map: Array<{ name: string }>;
	conditions: Array<{ town: string; credit: object; terms: string; commercial_use: string; only_on_the_map?: { see: string } }>;
	sources: Record<string, { title: string }>;
	total: number;
	next_offset?: number;
	list: string;
	important?: string;
	nearest_mapped_street: object;
	stretches: Array<Stretch & { distance_m: number }>;
	streets: Array<{ street_name: string | null; place: number }>;
}
const told = async (path: string, status = 200) => {
	const response = await get(path);
	expect(response.status).toBe(status);
	return response.json<Told>();
};
async function tool(name: string, args: Record<string, string | number>): Promise<Told> {
	const client = new Client({ name: "test", version: "1" });
	await client.connect(new StreamableHTTPClientTransport(new URL(`${SITE}/mcp`), { fetch: send }));
	const { content } = await client.callTool({ name, arguments: args });
	await client.close();
	const body: Told = JSON.parse(content[0].type === "text" ? content[0].text : "");
	return body;
}

describe("streets near a point", () => {
	it("lists those with a narrow sidewalk, nearest first, with line, source and terms", async () => {
		const { stretches, conditions, sources, total } = await told(`near?${POINT}&narrower_than_m=1.5&limit=100`);
		expect(stretches.length).toBe(total);
		expect(total).toBeGreaterThan(5);
		expect(stretches.map(({ distance_m }) => distance_m)).toEqual(stretches.map(({ distance_m }) => distance_m).toSorted((a, b) => a - b));
		for (const { widths, line } of stretches) {
			expect(line.length).toBeGreaterThan(1);
			expect(
				widths.some(({ part, state, max_m }) => part === "sidewalk" && state === "existing" && typeof max_m === "number" && max_m <= 1.5),
			).toBe(true);
			expect(widths.every(({ source }) => source in sources)).toBe(true);
		}
		expect(conditions).toMatchObject([{ town: "athens", credit: { en: expect.any(String) }, commercial_use: expect.any(String) }]);
		expect((await told(`near?${POINT}&limit=100`)).total).toBeGreaterThan(total);
	});

	it("says the same as the MCP server", async () => {
		const ours = await told(`near?${POINT}&sidewalk=missing`);
		const theirs = await tool("streets_in_area", { lat: 37.9868, lon: 23.7343, sidewalk: "missing" });
		expect(ours.stretches.map(({ id, widths }) => ({ id, widths }))).toEqual(theirs.stretches.map(({ id, widths }) => ({ id, widths })));
		expect(ours.total).toBe(theirs.total);
	});

	it("reads on without doubles", async () => {
		const first = await told(`near?${POINT}&limit=4`);
		const next = await told(`near?${POINT}&limit=4&offset=${first.next_offset}`);
		expect(new Set([...first.stretches, ...next.stretches].map(({ id }) => id)).size).toBe(8);
	});

	it("does not take a place without data for one without streets, and names no tool", async () => {
		const body = await told("near?lat=36.5&lon=25.9");
		expect(body).toMatchObject({ total: 0, stretches: [], nearest_mapped_street: expect.any(Object) });
		expect(body.note).toContain("not a finding");
		expect(JSON.stringify(body)).not.toContain("list_towns");
	});

	it("keeps the non-commercial terms of Lamia beside its widths, and links to the map itself", async () => {
		const { conditions } = await told("near?lat=38.9&lon=22.434&radius_m=225");
		expect(conditions).toMatchObject([{ town: "lamia", commercial_use: "no" }]);
		const dafni = await told("narrowest?town=dafni-ymittos");
		expect(dafni.conditions[0].only_on_the_map?.see).toMatch(/^https:\/\/.+\/dafni-ymittos$/);
	});
});

describe("the narrowest streets of a town", () => {
	it("says the same as the MCP server, by any name of the town", async () => {
		const ours = await told(`narrowest?town=${encodeURIComponent("Χανιά")}`);
		const theirs = await tool("narrowest_streets", { town: "chania" });
		expect(ours.streets).toEqual(theirs.streets);
		expect(ours.streets.length).toBe(15);
	});

	it("gives planned widths only when they are asked for, and calls them planned", async () => {
		const today = await told("narrowest?town=larissa&part=street");
		expect(today).toMatchObject({ total: 0, streets: [] });
		expect(today.note).toContain("not a finding");
		const plan = await told("narrowest?town=larissa&part=street&kind=city_plan");
		expect(plan.list).toContain("planned");
		expect(plan.important).toContain("planned widths");
		expect(plan.streets.length).toBeGreaterThan(0);
	});

	it("says why a town has no data", async () => {
		const aegina = await told("narrowest?town=Aegina", 404);
		expect(aegina.not_on_the_map[0].name).toBe("Aegina");
		expect(aegina.note).toBeUndefined();
		expect((await told("narrowest?town=qqqqqqqq", 404)).towns).toContain("athens");
	});
});

describe("the addresses", () => {
	it.each([
		["near", "lat"],
		["near?lat=91&lon=23.7", "lat"],
		[`near?${POINT}&radius_m=5000`, "radius_m"],
		[`near?${POINT}&narrower_than=1.5`, "narrower_than"], // misspelt: an answer without the limit would mislead
		["narrowest", "town"],
	])("refuses %s and says what is wrong", async (path, name) => {
		const { problems } = await told(path, 400);
		expect(problems.join()).toContain(name);
	});

	it("lets pages of other sites ask, and only read", async () => {
		const response = await get(`near?${POINT}`, { headers: { Origin: "https://app.example" } });
		expect(response.headers.get("Access-Control-Allow-Origin")).toBe("*");
		expect(response.headers.get("Cache-Control")).toContain("max-age=3600");
		await response.body?.cancel();
		expect((await get("near", { method: "OPTIONS" })).status).toBe(204);
		const sent = await get("near", { method: "POST", body: "{}" });
		expect(sent.status).toBe(405);
		await sent.body?.cancel();
		expect((await told("else", 404)).error).toContain("no such address");
	});

	it("does not hide the files of the dataset", async () => {
		const file = await env.ASSETS.fetch(`${SITE}/data/v1/index.json`);
		expect(Object.keys((await file.json<{ towns: object }>()).towns)).toContain("athens");
	});

	it("shares its limit a minute with the MCP server", async () => {
		const statuses: Array<number> = [];
		for (let i = 0; i < 121; i += 1) {
			const response = await get("else");
			statuses.push(response.status);
			await response.body?.cancel();
		}
		expect(statuses.slice(0, 120).every((status) => status === 404)).toBe(true);
		const refused = await get(`near?${POINT}`);
		expect(refused.status).toBe(429);
		expect(refused.headers.get("Retry-After")).toBe("60");
		await refused.body?.cancel();
		const mcp = await send(`${SITE}/mcp`, { method: "POST", body: "{}", headers: { "Content-Type": "application/json" } });
		expect(mcp.status).toBe(429);
		await mcp.body?.cancel();
	});
});
