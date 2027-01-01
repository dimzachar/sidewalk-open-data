import { env, exports } from "cloudflare:workers";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { afterEach, beforeEach, describe, expect, it } from "vite-plus/test";
import { flat, middle, suggestions, touches } from "../../worker/geometry.ts";
import type { Feature, Side, Stretch, Town, Width } from "../../worker/open-data.ts";

const SITE = "https://map.example";
// a block beside Plateia Exarcheion in Athens, the example of docs/mcp.md
const BLOCK = { south: 37.9855, west: 23.7325, north: 37.988, east: 23.736 };
let visitor = 0;
let client: Client;

const send = (request: Request | string | URL, init?: RequestInit) => {
	const asked = new Request(request, init);
	asked.headers.set("CF-Connecting-IP", `198.51.100.${visitor}`);
	return exports.default.fetch(asked);
};
const post = (body: string, headers: Record<string, string> = {}) =>
	send(`${SITE}/mcp`, {
		method: "POST",
		body,
		headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream", ...headers },
	});
async function connect(mode: "legacy" | "auto") {
	const made = new Client({ name: "test", version: "1" }, { versionNegotiation: { mode } });
	await made.connect(new StreamableHTTPClientTransport(new URL(`${SITE}/mcp`), { fetch: send }));
	return made;
}
interface Told extends Stretch {
	sidewalks: string;
	line_starts: { lat: number; lon: number };
	distance_m: number;
	where?: string;
	recorded: Record<"road" | "sidewalk_left" | "sidewalk_right", string>;
	suggested: {
		sidewalk_left_m: number | null;
		sidewalk_right_m: number | null;
		because: Record<"sidewalk_left" | "sidewalk_right", string>;
	};
}
interface Plan {
	state: string;
	known: { en: string };
	source_kind: string | null;
	url: string | null;
}
interface Cited {
	page: string;
	statement: { en: string };
	counts: { en: string };
}
/** Every field of every tool. The tests look at those that the tool gives. */
interface Answer {
	towns: Array<{
		town: string;
		credit: { en: string };
		commercial_use: string;
		length_km?: number;
		in_the_next_municipality?: { where: Array<{ lies_in: string; stretches: number }> };
		own_finding?: Cited | true;
		accessibility_plan: Plan | string;
	}>;
	for_the_council?: { report: string; report_in_greek: string; districts?: string };
	own_finding: Cited;
	conditions: Array<object>;
	sources: Record<string, { title: string; method: string }>;
	stretches: Array<Told>;
	metres_of_street_in_the_area: Record<string, number>;
	metres_in_this_part: Record<string, number>;
	features: Array<Feature & { distance_m: number; date?: string }>;
	in_the_area: Record<string, Record<string, number>>;
	how_to_read: string;
	towns_with_any: Array<string>;
	about_marks: {
		how_to_read: string;
		towns: Array<{ town: string; recorded: Array<{ subject: string; date: string | null; source: string }> }>;
	};
	next_offset: number;
	note: string;
	street: string;
	names: Array<string>;
	parts: number;
	stretches_in_all: number;
	places: Array<{ id: string; name: string; metres_without_a_good_side: number }>;
	page: string;
	name: string;
	id: string;
	total: number;
	limits: Array<string>;
	towns_with_a_list: Array<string>;
	page_with_the_ready_letter: string;
	finding: string;
	list: string;
	important: string;
	streets_ranked: number;
	lists_there_are: Array<string>;
	streets_by_typical_class: Array<{ min_m: number | null; max_m: number | null; streets: number }>;
	streets: Array<{
		map: string;
		ready_letter: string;
		metres_without_a_good_side: number;
		place: number;
		street_name: string | null;
		typical: object;
		read_m: number;
		missing_m: number;
		unread_m: number;
	}>;
}
async function ask(name: string, args: object = {}) {
	const { content, isError } = await client.callTool({ name, arguments: { ...args } });
	const [part] = content;
	const text = part.type === "text" ? part.text : "";
	const body: Answer = isError ? {} : JSON.parse(text);
	return { text, isError: isError ?? false, body };
}

beforeEach(async () => {
	visitor += 1;
	client = await connect("auto");
});
afterEach(() => client.close());

describe("the protocol", () => {
	it.each(["legacy", "auto"] as const)("serves a real client, %s", async (mode) => {
		const other = await connect(mode);
		const { tools } = await other.listTools();
		expect(tools.map(({ name }) => name)).toEqual([
			"list_towns",
			"streets_in_area",
			"ramps_and_crossings",
			"find_street",
			"narrowest_streets",
			"worst_streets",
			"bad_streets_near_place",
			"find_places",
			"street_model",
		]);
		expect(tools.every(({ annotations }) => annotations?.readOnlyHint)).toBe(true);
		expect(other.getInstructions()).toContain("Never report unknown as missing");
		await other.close();
	});

	it("lets pages of other sites ask, and refuses what is not a site", async () => {
		const allowed = await post("{}", { Origin: "https://game.example" });
		expect(allowed.status).not.toBe(403);
		expect(allowed.headers.get("Access-Control-Allow-Origin")).toBe("*");
		expect((await post("{}", { Origin: "null" })).status).toBe(403);
		expect((await send(`${SITE}/mcp`, { method: "OPTIONS" })).status).toBe(204);
	});

	it("sends a person with a browser to the guide", async () => {
		const response = await send(`${SITE}/mcp`, { headers: { Accept: "text/html" }, redirect: "manual" });
		expect(response.headers.get("Location")).toContain("docs/mcp.md");
	});

	it("refuses several questions in one request", async () => {
		const question = { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "list_towns", arguments: {} } };
		expect((await post(JSON.stringify(question))).status).toBe(200);
		expect((await post(`\n ${JSON.stringify([question, question])}`)).status).toBe(400);
	});

	it("holds no connection open for news, because there never is any", async () => {
		const meta = {
			"io.modelcontextprotocol/protocolVersion": "2026-07-28",
			"io.modelcontextprotocol/clientInfo": { name: "test", version: "1" },
			"io.modelcontextprotocol/clientCapabilities": {},
		};
		const params = { notifications: { toolsListChanged: true }, _meta: meta };
		const response = await post(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "subscriptions/listen", params }), {
			"MCP-Protocol-Version": "2026-07-28",
			"Mcp-Method": "subscriptions/listen",
		});
		expect(response.headers.get("Content-Type")).toContain("application/json");
		expect(await response.json()).toHaveProperty("error");
	});

	it("refuses long messages, and floods with a time to wait", async () => {
		expect((await post(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "x".repeat(9000) }))).status).toBe(413);
		const answers = await Promise.all(Array.from({ length: 150 }, () => post("{}")));
		const refused = answers.find(({ status }) => status === 429);
		expect(refused?.headers.get("Retry-After")).toBe("60");
		expect(await refused?.text()).toContain("/data/v1/");
	});
});

/** A file of the open dataset, as the server reads it. */
const read = async <File>(file: string): Promise<File> => (await env.ASSETS.fetch(`${SITE}/data/v1/${file}`)).json();

describe("the answers", () => {
	it("name the source, credit and terms of every town", async () => {
		const { body } = await ask("list_towns", { details: true });
		expect(body.towns.length).toBeGreaterThan(4);
		for (const town of body.towns) {
			expect(town.credit.en, town.town).toBeTruthy();
			expect(["yes", "no", "not stated"]).toContain(town.commercial_use);
		}
		const lamia = (await ask("streets_in_area", { lat: 38.8985, lon: 22.433, limit: 5 })).body;
		expect(lamia.conditions[0]).toMatchObject({
			town: "lamia",
			commercial_use: "no",
			important: expect.stringContaining("non-commercial"),
		});
		for (const { widths } of lamia.stretches) {
			expect(widths.every(({ source }) => source in lamia.sources)).toBe(true);
		}
	});

	it("name what only the map shows of a town", async () => {
		const { stretches } = await read<{ stretches: Array<Stretch> }>("towns/dafni-ymittos.json");
		const [lon, lat] = middle(stretches[0].line);
		const { body, text } = await ask("streets_in_area", { lat, lon, marked: "poor condition" });
		expect(body.important).toContain("only_on_the_map");
		expect(text).toContain("the condition of the sidewalks, as the municipality’s plan rates it");
		expect((await ask("list_towns", { town: "orestiada" })).text).not.toContain("only_on_the_map");
	});

	it("say where a street without a name is, in the words of the pages", async () => {
		const [numbers, english, greek] = await (
			await env.ASSETS.fetch(`${SITE}/ask/unnamed/agrinio.json`)
		).json<[Record<string, number>, Array<string>, Array<string>]>();
		const { stretches } = await read<{ stretches: Array<Stretch> }>("towns/agrinio.json");
		const there = stretches.find(({ id }) => english[numbers[id]]?.startsWith("Unnamed street between "))!;
		const [lon, lat] = middle(there.line);
		const box = { south: lat - 0.0005, west: lon - 0.0005, north: lat + 0.0005, east: lon + 0.0005, limit: 250 };
		for (const [language, words] of [
			["en", english],
			["el", greek],
		] as const) {
			for (const { body } of [
				await ask("streets_in_area", { lat, lon, radius_m: 60, language }),
				await ask("street_model", { ...box, language }),
			]) {
				expect(body.stretches.some(({ id }) => id === there.id)).toBe(true);
				for (const { id, street_name, where } of body.stretches) {
					expect(where, id).toBe(street_name ? undefined : words[numbers[id]]);
				}
			}
		}
	});

	it("join the names that Lamia's terms keep apart from the widths", async () => {
		const streets = await read<Record<string, { ids: Array<string> }>>("streets/lamia.json");
		const { body } = await ask("streets_in_area", { lat: 38.8985, lon: 22.433, limit: 5 });
		for (const { id, street_name, where } of body.stretches) {
			const name = Object.keys(streets).find((key) => streets[key].ids.includes(id));
			expect(street_name ?? where).toBeTruthy();
			expect(street_name).toBe(name);
		}
	});

	it("leave the streets of the next municipality out of a town's totals, and name it on the street", async () => {
		const { towns } = await read<{ towns: Record<string, Town> }>("index.json");
		const [rafina] = (await ask("list_towns", { town: "rafina" })).body.towns;
		expect(rafina.length_km).toBe(towns.rafina.without_next_municipality?.length_km);
		expect(rafina.length_km).toBeLessThan(towns.rafina.length_km);
		expect(rafina.in_the_next_municipality?.where).toEqual(towns.rafina.next_municipality);
		expect((await ask("list_towns", { town: "chalandri" })).text).not.toContain("in_the_next_municipality");
		const { stretches } = await read<{ stretches: Array<Stretch> }>("towns/rafina.json");
		const there = stretches.find(({ lies_in }) => lies_in)!;
		const [lon, lat] = middle(there.line);
		const { body } = await ask("streets_in_area", { lat, lon, limit: 5 });
		expect(body.stretches.find(({ id }) => id === there.id)?.lies_in).toBe(there.lies_in);
	});

	it("list the towns in short, and one with its details", async () => {
		const short = await ask("list_towns");
		const { body: full } = await ask("list_towns", { details: true });
		expect(short.body.towns.map(({ town }) => town)).toEqual(full.towns.map(({ town }) => town));
		expect(short.text.length / short.body.towns.length).toBeLessThan(200);
		expect(short.body.towns.find(({ town }) => town === "heraklion")).toMatchObject({
			name_el: "Ηράκλειο",
			today: [],
			commercial_use: expect.any(String),
		});
		expect(short.body.towns.find(({ town }) => town === "athens")).toMatchObject({ today: ["road", "sidewalk"], planned: [] });
		const { body } = await ask("list_towns", { town: "Λαμία" });
		expect(body.towns).toEqual(full.towns.filter(({ town }) => town === "lamia"));
		expect((await ask("list_towns", { town: "nowhere" })).isError).toBe(true);
		// a client may leave the arguments out, as before
		expect((await client.callTool({ name: "list_towns" })).isError ?? false).toBe(false);
	});

	it("cite a municipality's own finding with its page and what it counts, and none of a town whose terms keep it out", async () => {
		const own = (await ask("worst_streets", { town: "chania" })).body.own_finding;
		expect(own).toMatchObject({ page: "123", published: "2020-03", statement: { en: expect.stringContaining("68%") } });
		expect(own.counts.en).toContain("Obstacles count");
		expect((await ask("list_towns", { town: "chania" })).body.towns[0].own_finding).toEqual(own);
		const short = (await ask("list_towns")).body.towns;
		expect(short.find(({ town }) => town === "chania")?.own_finding).toBe(true);
		expect(short.find(({ town }) => town === "lamia")?.own_finding).toBeUndefined();
		expect((await ask("list_towns", { town: "lamia" })).text).not.toContain("own_finding");
	});

	it("say how far a municipality's accessibility plan is, whose page says so, and that nothing found is not no plan", async () => {
		const [tripoli] = (await ask("list_towns", { town: "tripoli" })).body.towns;
		expect(tripoli.accessibility_plan).toMatchObject({
			state: "approved",
			source_kind: "news_report",
			url: expect.stringContaining("https://"),
		});
		const [karditsa] = (await ask("list_towns", { town: "karditsa" })).body.towns;
		expect(karditsa.accessibility_plan).toMatchObject({
			state: "nothing_found",
			source_kind: null,
			known: { en: expect.stringContaining("does not mean that there is none") },
		});
		const { body } = await ask("list_towns");
		expect(body.towns.find(({ town }) => town === "karditsa")?.accessibility_plan).toBe("nothing_found");
	});

	it("find the streets around a point, nearest first, and read on", async () => {
		const place = { lat: 37.9868, lon: 23.7343, radius_m: 200 };
		const first = (await ask("streets_in_area", { ...place, limit: 5 })).body;
		const next = (await ask("streets_in_area", { ...place, limit: 5, offset: first.next_offset })).body;
		const both = [...first.stretches, ...next.stretches];
		expect(new Set(both.map(({ id }) => id)).size).toBe(10);
		const away = both.map(({ distance_m }) => distance_m);
		expect(away).toEqual(away.toSorted((a, b) => a - b));
		expect(first.metres_of_street_in_the_area).toEqual(next.metres_of_street_in_the_area);
	});

	it("tell a missing sidewalk from an unknown one", async () => {
		const place = { lat: 38.0, lon: 23.76, radius_m: 225, limit: 100 };
		const missing = (await ask("streets_in_area", { ...place, sidewalk: "missing" })).body.stretches;
		const unknown = (await ask("streets_in_area", { ...place, sidewalk: "not fully known" })).body.stretches;
		expect(missing.length + unknown.length).toBeGreaterThan(0);
		expect(missing.every((s) => [s.sidewalk_left, s.sidewalk_right].includes("none"))).toBe(true);
		expect(unknown.some((s) => [s.sidewalk_left, s.sidewalk_right].includes("none"))).toBe(false);
	});

	it("never call a street missing or narrow that was rebuilt after its widths were recorded", async () => {
		const place = { lat: 38.4624, lon: 23.5961, radius_m: 225, limit: 100 };
		const { body } = await ask("streets_in_area", place);
		const all = [...body.stretches];
		for (let next = body.next_offset; next;) {
			const more = (await ask("streets_in_area", { ...place, offset: next })).body;
			all.push(...more.stretches);
			next = more.next_offset;
		}
		const rebuilt = all.filter((s: Told) => s.rebuilt_by);
		expect(rebuilt.length).toBeGreaterThan(10);
		expect(rebuilt.every((s: Told) => s.sidewalks === "rebuilt since the recording")).toBe(true);
		expect(body.metres_of_street_in_the_area["rebuilt since the recording"]).toBeGreaterThan(500);
		for (const only of [{ sidewalk: "missing" }, { narrower_than_m: 1.5 }, { marked: "poor condition" }]) {
			const some = (await ask("streets_in_area", { ...place, ...only })).body.stretches;
			expect(some.length).toBeGreaterThan(0);
			expect(some.some((s: Told) => s.rebuilt_by)).toBe(false);
		}
	});
	it("say what is in the way, with its year, its source and its limits", async () => {
		const place = { lat: 37.9868, lon: 23.7343, radius_m: 200, limit: 100 };
		const { body } = await ask("streets_in_area", { ...place, marked: "something in the way" });
		expect(body.stretches.length).toBeGreaterThan(0);
		for (const { marks } of body.stretches) {
			expect(Object.values(marks ?? {}).some(({ in_the_way }) => in_the_way && !in_the_way.includes("none"))).toBe(true);
		}
		expect(body.about_marks.how_to_read).toContain("nobody recorded where");
		expect(body.about_marks.towns[0].recorded).toContainEqual({
			subject: "guide_path",
			extents: ["side"],
			date: "2022",
			source: "athens-marks",
		});
		expect(body.sources["athens-marks"].title).toContain("Walkable Athens");
		const poor = (await ask("streets_in_area", { ...place, marked: "poor condition" })).body.stretches;
		expect(poor.length).toBeGreaterThan(0);
		expect(poor.every(({ marks }) => [marks?.left?.condition, marks?.right?.condition].includes("poor"))).toBe(true);
	});

	it("give the exact places in Chania with the year of the survey, and where the line starts", async () => {
		const { body } = await ask("find_street", { town: "chania", name: "Σελίνου" });
		const exact = body.stretches.filter(({ marks }) => marks?.left?.places ?? marks?.right?.places);
		expect(exact.length).toBeGreaterThan(0);
		expect(exact.every(({ line_starts: at }) => at.lat > 35 && at.lon > 23)).toBe(true);
		expect(body.about_marks.towns).toMatchObject([
			{
				town: "chania",
				recorded: [
					{ subject: "in_the_way", date: "2019" },
					{ subject: "parked_on_sidewalk", date: "2019" },
				],
			},
		]);
	});

	it("give the worn sidewalks of Irakleio, and name no side where the plan does not", async () => {
		const { body } = await ask("streets_in_area", { lat: 38.0592, lon: 23.7724, radius_m: 200, marked: "poor condition" });
		expect(body.stretches.length).toBeGreaterThan(0);
		for (const { marks } of body.stretches) {
			expect(Object.values(marks ?? {}).some(({ condition }) => condition === "worn")).toBe(true);
		}
		expect(body.stretches.some(({ marks }) => marks?.narrower?.condition && !marks.left && !marks.right)).toBe(true);
		expect(body.about_marks.towns).toMatchObject([{ town: "irakleio", recorded: [{ subject: "condition", date: "2019-12" }] }]);
		expect(body.about_marks.how_to_read).toContain("narrower");
		expect(body.sources["irakleio-marks"].title).toContain("Irakleio");
	});

	it("give the vehicles on the sidewalks of Chania, and add up each count once", async () => {
		const { body } = await ask("streets_in_area", {
			lat: 35.5157,
			lon: 24.0233,
			radius_m: 225,
			marked: "vehicles on the sidewalk",
			limit: 40,
		});
		const counts = body.stretches.flatMap(({ marks }) =>
			Object.values(marks ?? {}).flatMap(({ parked_on_sidewalk: at }) => (at ? [at] : [])),
		);
		const once = new Map(counts.map(({ count_id, vehicles }) => [count_id, vehicles]));
		expect(once.size).toBeGreaterThan(0);
		expect(counts.length).toBeGreaterThan(once.size);
		expect(body.about_marks.towns[0]).toMatchObject({
			counted_here: { vehicles_on_the_sidewalk: [...once.values()].reduce((sum, n) => sum + n, 0), sides_of_blocks: once.size },
		});
		expect(body.about_marks.towns[0].recorded).toContainEqual({
			subject: "parked_on_sidewalk",
			extents: ["side"],
			date: "2019",
			source: "chania-parked",
		});
		expect(body.sources["chania-parked"].method).toContain("count_id once");
	});

	it("give the ramps and crossings around a point, with totals that the pages add up to", async () => {
		const place = { lat: 37.9868, lon: 23.7343, radius_m: 200 };
		const { body } = await ask("ramps_and_crossings", { ...place, limit: 100 });
		const away = body.features.map(({ distance_m }) => distance_m);
		expect(away).toEqual(away.toSorted((a, b) => a - b));
		expect(Math.max(...away)).toBeLessThanOrEqual(200);
		const counted = Object.values(body.in_the_area).flatMap((kinds) => Object.values(kinds));
		expect(counted.reduce((sum, n) => sum + n, 0)).toBe(body.total);
		expect(body.features.every(({ date }) => date === "2022")).toBe(true);
		expect(Object.keys(body.sources)).toEqual(["athens-access"]);
		const lacking = (await ask("ramps_and_crossings", { ...place, feature: "crossing", lacking: true, limit: 100 })).body.features;
		expect(lacking.length).toBeGreaterThan(0);
		expect(
			lacking.every(({ ramps, setting }) => ["none", "one_end"].includes(ramps ?? "") && setting !== "level_or_pedestrian_street"),
		).toBe(true);
	});

	it("give the plan's rating in Chania with its year, and call nothing missing that is not drawn", async () => {
		const chania = (await ask("ramps_and_crossings", { lat: 35.517195, lon: 24.010156, radius_m: 50 })).body;
		expect(chania.features[0]).toMatchObject({ feature: "ramp", rating: "adequate", source: "chania-ramps" });
		expect(chania.features.every(({ date }) => date === "2019")).toBe(true);
		const none = (await ask("ramps_and_crossings", { lat: 38.8985, lon: 22.433 })).body;
		expect(none.note).toContain("does not mean");
		expect(none.towns_with_any.toSorted()).toEqual(["agios-nikolaos", "athens", "chania", "corinth", "elounda"]);
	});

	it("give Corinth's ramps and guide paths without a rating, and find no missing one", async () => {
		const place = { lat: 37.9385, lon: 22.9505, radius_m: 225 };
		const { features } = (await ask("ramps_and_crossings", place)).body;
		expect(new Set(features.map(({ feature }) => feature))).toEqual(new Set(["ramp", "guide_path"]));
		expect(
			features.every(({ date, source, rating, condition }) => date === "2024" && source === "corinth-marks" && !rating && !condition),
		).toBe(true);
		expect((await ask("ramps_and_crossings", { ...place, lacking: true })).body.features).toEqual([]);
		expect((await ask("streets_in_area", { ...place, marked: "guide path" })).body.stretches.length).toBeGreaterThan(0);
	});

	it("do not take a town without marks for one with free sidewalks", async () => {
		const { body, text } = await ask("streets_in_area", { lat: 38.8985, lon: 22.433, marked: "something in the way" });
		expect(body.stretches).toEqual([]);
		expect(body.important).toContain("does not mean");
		expect(text).not.toContain("about_marks");
		const { text: closed } = await ask("list_towns", { town: "dafni-ymittos" });
		expect(closed).not.toContain('"marks"');
	});

	it("give the crossings of Chania that have no ramp at one end or both", async () => {
		const place = { lat: 35.5139, lon: 24.0193, radius_m: 225, feature: "crossing", limit: 100 };
		const all = (await ask("ramps_and_crossings", place)).body.features;
		const { body } = await ask("ramps_and_crossings", { ...place, lacking: true });
		expect(body.features.length).toBeGreaterThan(0);
		expect(all.length).toBeGreaterThan(body.features.length);
		expect(body.features.every(({ ramps, date }) => ["none", "one_end"].includes(ramps ?? "") && date === "2019")).toBe(true);
		expect(body.sources["chania-crossings"].method).toContain("within 6 m");
	});

	it("say that Chania's source did not look for a guide path or rate the condition", async () => {
		const place = { lat: 35.5075, lon: 24.006, radius_m: 100 };
		expect((await ask("streets_in_area", { ...place, marked: "something in the way" })).body.stretches.length).toBeGreaterThan(0);
		for (const marked of ["guide path", "poor condition"]) {
			const { body } = await ask("streets_in_area", { ...place, marked });
			expect(body.stretches).toEqual([]);
			expect(body.important).toContain(`records "${marked}"`);
		}
	});

	it("do not take an empty place for a finding", async () => {
		expect((await ask("streets_in_area", { lat: 36, lon: 25 })).body.note).toContain("not a finding");
	});

	it("find a street without its accents, in parts that do not repeat", async () => {
		const one = (await ask("find_street", { town: "athens", name: "ΠΑΤΗΣΙΩΝ" })).body;
		expect(one.street).toBe("Πατησίων");
		const seen: Array<string> = [];
		for (let part = 1; part <= one.parts; part += 1) {
			const { stretches } = (await ask("find_street", { town: "athens", name: "Πατησίων", part })).body;
			seen.push(...stretches.map(({ id }) => id));
		}
		expect(new Set(seen).size).toBe(seen.length);
		expect(seen.length).toBe(one.stretches_in_all);
		expect((await ask("find_street", { town: "athens", name: "αγιου" })).body.names.length).toBeGreaterThan(1);
		expect(await ask("find_street", { town: "no-such-town", name: "αγιου" })).toMatchObject({
			isError: true,
			text: expect.stringContaining("athens"),
		});
	});

	it("rank the streets of a town in its own classes, and share a place where the classes do", async () => {
		const first = (await ask("narrowest_streets", { town: "athens", limit: 5 })).body;
		const next = (await ask("narrowest_streets", { town: "athens", limit: 5, offset: first.next_offset })).body;
		expect(first.list).toBe("existing sidewalk, surveyed");
		expect(new Set([...first.streets, ...next.streets].map(({ street_name }) => street_name)).size).toBe(10);
		for (const street of first.streets) {
			expect(street).toMatchObject({ place: 1, typical: { min_m: null, max_m: 1 } });
			expect(street.read_m).toBeGreaterThanOrEqual(100);
		}
		expect(first.streets_by_typical_class.map(({ max_m }) => max_m)).toEqual([1, 2, null]);
		expect(first.streets_by_typical_class.reduce((sum, { streets }) => sum + streets, 0)).toBe(first.streets_ranked);
		expect(Object.keys(first.sources)).toHaveLength(1);
	});

	it("rank plans only when asked, and say that they are plans", async () => {
		const today = (await ask("narrowest_streets", { town: "heraklion", part: "street" })).body;
		expect(today.streets).toBeUndefined();
		expect(today.note).toContain("not a finding");
		expect(today.lists_there_are).toEqual(["planned street, city_plan"]);
		const plan = (await ask("narrowest_streets", { town: "heraklion", part: "street", kind: "city_plan" })).body;
		expect(plan.important).toContain("not the streets of today");
		expect(plan.streets.length).toBeGreaterThan(0);
	});

	it("name the streets of Lamia, whose names are kept apart, with its terms", async () => {
		const { body } = await ask("narrowest_streets", { town: "lamia" });
		expect(body.conditions[0]).toMatchObject({ town: "lamia", commercial_use: "no" });
		expect(body.streets.every(({ street_name }) => street_name)).toBe(true);
		expect((await ask("narrowest_streets", { town: "no-such-town" })).isError).toBe(true);
	});

	it("give the worst streets of a town as its page does, with source, limits and letter", async () => {
		const { body } = await ask("worst_streets", { town: "Αθηνα", language: "el" });
		const page = await (
			await env.ASSETS.fetch(`${SITE}/embed/worst/athens.json`)
		).json<{ el: { rows: Array<{ name: string; bad: number }> } }>();
		expect(body.streets.map((s) => [s.street_name, s.metres_without_a_good_side])).toEqual(page.el.rows.map((r) => [r.name, r.bad]));
		expect(body.page).toMatch(/^https:.*\/el\/worst\/athens$/);
		expect(body.streets.every(({ map, ready_letter }) => map.includes("/el#athens-") && ready_letter === `${map}/write`)).toBe(true);
		expect(body.limits.join(" ")).toContain("ελεύθερη ζώνη όδευσης");
		expect(Object.keys(body.sources)).toEqual(["athens-survey"]);
	});

	it("tell steps from pedestrian streets, in each stretch and in the metres of a street", async () => {
		const steps = (await ask("find_street", { town: "kastoria", name: "Δημ. Γιαννούση" })).body;
		expect(steps.metres_in_this_part.steps).toBeGreaterThan(0);
		expect(steps.metres_in_this_part["pedestrian street"]).toBeUndefined();
		expect(steps.stretches.every(({ on_foot, sidewalks }) => on_foot !== "steps" || sidewalks === "steps")).toBe(true);
		const ermou = (await ask("find_street", { town: "athens", name: "Ermou" })).body;
		expect(ermou.metres_in_this_part["pedestrian street"]).toBeGreaterThan(0);
		expect(ermou.metres_in_this_part.steps).toBeUndefined();
	});

	it("link to the question for the council of a town, with or without a list of worst streets", async () => {
		const kos = (await ask("worst_streets", { town: "kos" })).body;
		expect(kos.for_the_council).toMatchObject({
			report: expect.stringMatching(/^https:.*\/kos\?report$/),
			report_in_greek: expect.stringMatching(/\/kos\?report&lang=el$/),
		});
		expect(kos.for_the_council?.districts).toBeUndefined();
		expect((await ask("worst_streets", { town: "athens" })).body.for_the_council?.districts).toContain("district 1 of 7");
		const { body } = await ask("worst_streets", { town: "glyfada" });
		expect(body.streets).toBeUndefined();
		expect(body.for_the_council?.report).toContain("/glyfada?report");
		expect((await ask("list_towns", { town: "glyfada" })).body.for_the_council).toEqual(body.for_the_council);
	});

	it("say with every figure which streets it is of, so that a share is not taken for the town's", async () => {
		const area = (await ask("streets_in_area", { lat: 38.028004, lon: 23.8074, limit: 1 })).body;
		const ranking = (await ask("narrowest_streets", { town: "chalandri", limit: 1 })).body;
		for (const { conditions } of [area, ranking]) {
			expect(conditions[0]).toMatchObject({ town: "chalandri", covers: expect.stringContaining("not the share of the town") });
		}
		for (const town of ["orestiada", "serres"]) {
			const { body } = await ask("narrowest_streets", { town, limit: 1 });
			expect(body.conditions[0]).toMatchObject({ town, covers: expect.stringContaining("probably narrower") });
		}
	});

	it("speak of planned widths only where a town has some", async () => {
		const { body } = await ask("worst_streets", { town: "lemnos" });
		expect(body.important).toContain("No source here records the sidewalks");
		expect(body.important).not.toContain("Planned");
	});

	it("never take planned widths for the worst streets", async () => {
		const { body } = await ask("worst_streets", { town: "heraklion" });
		expect(body.streets).toBeUndefined();
		expect(body.note).toContain("not a finding");
		expect(body.important).toContain("Planned widths");
		expect(body.towns_with_a_list).toContain("athens");
		expect((await ask("bad_streets_near_place", { town: "heraklion", kind: "school" })).body.important).toContain("Planned widths");
	});

	it("find a school by its name in either alphabet, and lead to its letter", async () => {
		const school = { town: "athens", kind: "school" };
		const { body } = await ask("bad_streets_near_place", { ...school, name: "66 γυμνασιο" });
		expect(body.name).toBe("66ο Γυμνάσιο Αθηνών");
		expect(body.finding).toContain("on either side");
		expect(body.page_with_the_ready_letter).toMatch(/\/school\/athens\/[\d.]+-[\d.]+$/);
		expect((await env.ASSETS.fetch(`${SITE}${new URL(body.page_with_the_ready_letter).pathname}`)).status).toBe(200);
		expect((await ask("bad_streets_near_place", { ...school, name: "Gymnasio 66o" })).body.id).toBe(body.id);
		expect((await ask("bad_streets_near_place", { ...school, id: body.id })).body.streets).toEqual(body.streets);
		expect((await ask("bad_streets_near_place", { ...school, name: "66 Λύκειο" })).body.id).not.toBe(body.id);
	});

	it("know a school by the id that one of its pieces had", async () => {
		const chania = { town: "chania", kind: "school" };
		const { body } = await ask("bad_streets_near_place", { ...chania, id: "35.51868-24.04271" });
		expect(body.name).toBe("10ο Δημοτικό Σχολείο Χανίων");
		expect((await ask("bad_streets_near_place", { ...chania, id: body.id })).body.streets).toEqual(body.streets);
	});

	it("list the places when several fit, and call nothing good that is not there", async () => {
		const stops = { town: "athens", kind: "bus_stop" };
		const first = (await ask("bad_streets_near_place", { ...stops, limit: 5 })).body;
		const next = (await ask("bad_streets_near_place", { ...stops, limit: 5, offset: first.next_offset })).body;
		const metres = [...first.places, ...next.places].map((place) => place.metres_without_a_good_side);
		expect(metres).toEqual(metres.toSorted((a, b) => b - a));
		expect(new Set([...first.places, ...next.places].map(({ id }) => id)).size).toBe(10);
		for (const name of ["no such stop", "...", "Συνταγμα zzz"]) {
			expect((await ask("bad_streets_near_place", { ...stops, name })).body.note).toContain("not a finding");
		}
	});

	it("does not say 0 m without a sidewalk where the source cannot tell", async () => {
		const { places } = (await ask("bad_streets_near_place", { town: "thessaloniki", kind: "school", limit: 1 })).body;
		const { text, body } = await ask("bad_streets_near_place", { town: "thessaloniki", kind: "school", id: places[0].id });
		expect(text).not.toContain("of_them_without_any_sidewalk");
		expect(body.limits.join(" ")).toContain("does not say where a sidewalk is missing");
	});

	it("list schools", async () => {
		const { places } = (await ask("find_places", { kind: "school" })).body;
		expect(places[0]).toMatchObject({ kind: "school", lat: expect.any(Number), lon: expect.any(Number) });
	});

	it("give a block of Athens in metres, with data and suggestions apart", async () => {
		const { body } = await ask("street_model", BLOCK);
		expect(body.stretches.length).toBeGreaterThan(5);
		// the stretch that docs/mcp.md shows
		expect(body.stretches.find(({ id }) => id === "ath-1316")?.suggested).toMatchObject({
			road_m: 7,
			sidewalk_left_m: 1.5,
			sidewalk_right_m: 0.5,
		});
		for (const { line, recorded, suggested } of body.stretches) {
			expect(line.flat().every((n) => Math.abs(n) < 1000)).toBe(true);
			for (const side of ["left", "right"] as const) {
				const width = suggested[`sidewalk_${side}_m`];
				if (recorded[`sidewalk_${side}`] === "none") {
					expect(width).toBe(0);
				}
				if (recorded[`sidewalk_${side}`] === "unknown" && width !== null) {
					expect(suggested.because[`sidewalk_${side}`]).toBe("copied from other side");
				}
			}
		}
	});

	it("stay in place when boxes share an origin", async () => {
		const origin = { origin_lat: 37.98, origin_lon: 23.73 };
		const lines = async (box: typeof BLOCK) =>
			new Map((await ask("street_model", { ...box, ...origin })).body.stretches.map((s) => [s.id, s.line]));
		const [here, beside] = [await lines(BLOCK), await lines({ ...BLOCK, west: 23.736, east: 23.7395 })];
		const shared = [...here].filter(([id]) => beside.has(id));
		expect(shared.length).toBeGreaterThan(0);
		for (const [id, line] of shared) {
			expect(beside.get(id)).toEqual(line);
		}
	});

	it("refuse a box that is too large or upside down", async () => {
		expect((await ask("street_model", { ...BLOCK, south: 37.9 })).text).toContain("at most 450 by 450 m");
		expect((await ask("street_model", { ...BLOCK, south: 38 })).isError).toBe(true);
	});
});

const width = (part: Width["part"], min_m: number | null, max_m: number | null, more: Partial<Width> = {}): Width => ({
	part,
	side: null,
	state: "existing",
	kind: "surveyed",
	figure: min_m === max_m ? "single" : "class",
	min_m,
	max_m,
	source: "x",
	...more,
});
const stretch = (...widths: Array<Width>): Stretch => ({
	id: "a",
	town: "t",
	length_m: 10,
	sidewalk_left: "unknown",
	sidewalk_right: "unknown",
	road: "unknown",
	planned: "unknown",
	line: [
		[23.7, 38],
		[23.8, 38],
	],
	widths,
});
const sidewalk = (side: Side, min: number | null, max: number | null) => width("sidewalk", min, max, { side });

describe("suggested widths", () => {
	it.each([
		["a figure", [width("road", 6, 6)], 6, "one figure"],
		["a range", [width("road", 5.5, 7.5)], 6.5, "middle of range"],
		["a finer figure inside it", [width("road", 5.5, 7.5), width("road", 6.1, 6.1, { kind: "outline" })], 6.1, "figure inside range"],
		["a finer figure outside it", [width("road", 5.5, 7.5), width("road", 9, 9, { kind: "outline" })], 6.5, "middle of range"],
		["an open top", [width("road", 11, null)], 11.5, "open range"],
		["an open bottom", [width("road", null, 5.5)], 5, "open range"],
		["a plan", [width("road", 8, 8, { state: "planned", kind: "proposal" })], null, "no data"],
		["an estimate", [width("road", 8, 8, { kind: "estimated" })], null, "no data"],
		["nothing", [], null, "no data"],
	])("from %s", (_, widths, width_m, because) => {
		expect(suggestions(stretch(...widths)).road).toEqual({ width_m, because });
	});

	it("copy a sidewalk only to an unknown side", () => {
		expect(suggestions(stretch(sidewalk("left", 1, 2)))).toMatchObject({
			left: { width_m: 1.5 },
			right: { width_m: 1.5, because: "copied from other side" },
		});
		expect(suggestions(stretch(sidewalk("left", 1, 2), { ...sidewalk("right", 0, 0), figure: "none" })).right).toEqual({
			width_m: 0,
			because: "none recorded",
		});
	});
});

it("measures in metres, x east and z south", () => {
	const [, [x, z]] = flat(
		[
			[23.73, 37.98],
			[23.74, 37.97],
		],
		{ lat: 37.98, lon: 23.73 },
	);
	expect(x).toBeCloseTo(878.5, 0);
	expect(z).toBeCloseTo(1109.9, 0);
	expect(
		middle([
			[23.73, 37.98],
			[23.74, 37.98],
		]),
	).toEqual([23.735, 37.98]);
});

it("keeps a street that only crosses the box", () => {
	const box = { south: 1, north: 2, west: 1, east: 2 };
	const crosses = (line: Array<[number, number]>) => touches(line, box);
	expect(crosses([[0, 1.5], [3, 1.5]])).toBe(true); // prettier-ignore
	expect(crosses([[0, 0], [3, 0.5]])).toBe(false); // prettier-ignore
	expect(crosses([[0, 2.5], [2.5, 0]])).toBe(true); // prettier-ignore
	expect(crosses([[1.5, 1.5], [1.6, 1.6]])).toBe(true); // prettier-ignore
});
