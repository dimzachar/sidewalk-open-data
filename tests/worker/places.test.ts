import { env, exports } from "cloudflare:workers";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { afterEach, beforeEach, expect, it } from "vite-plus/test";
import type { Finds, Found } from "../../worker/open-data.ts";
import { keysOf, placesCalled } from "../../worker/places.ts";

const SITE = "https://map.example";
let visitor = 0;
let client: Client;

interface Place {
	name: string;
	kind: string;
	town: string;
	lat: number;
	lon: number;
	nearest_mapped_street_m: number;
	nearest_mapped_street_at?: { lat: number; lon: number };
	important?: string;
}
interface Missing {
	name: string;
	name_el: string;
	why: { en: string; el: string };
	page?: string;
	town_of_the_same_municipality_with_data?: string;
}
interface Answer {
	places: Array<Place>;
	total: number;
	note: string;
	on_the_map?: boolean;
	not_on_the_map?: Array<Missing>;
	also_a_town_with_data?: Array<string>;
	also_a_town_that_is_not_on_the_map?: Array<Missing>;
	sounds_the_same_and_is_not_on_the_map?: Array<Missing>;
	did_you_mean?: { places?: Array<Place>; towns_with_data?: Array<{ town: string }>; towns_not_on_the_map?: Array<Missing> };
	towns: Array<{ town: string }>;
	stretches: Array<object>;
	nearest_mapped_street?: {
		distance_m?: number;
		lat: number;
		lon: number;
		further_than_m?: number;
		nearest_town_with_data?: string;
		about_km?: number;
	};
}
async function ask(name: string, args: object): Promise<Answer> {
	const { content, isError } = await client.callTool({ name, arguments: { ...args } });
	const [part] = content;
	const text = part.type === "text" ? part.text : "";
	const body: Answer = isError ? { note: text, places: [], total: 0, towns: [], stretches: [] } : JSON.parse(text);
	return body;
}
const file = async <T>(name: string) => (await env.ASSETS.fetch(`${SITE}/ask/${name}.json`)).json<T>();

beforeEach(async () => {
	visitor += 1;
	client = new Client({ name: "test", version: "1" }, { versionNegotiation: { mode: "auto" } });
	const send = (request: Request | string | URL, init?: RequestInit) => {
		const asked = new Request(request, init);
		asked.headers.set("CF-Connecting-IP", `203.0.113.${visitor}`);
		return exports.default.fetch(asked);
	};
	await client.connect(new StreamableHTTPClientTransport(new URL(`${SITE}/mcp`), { fetch: send }));
});
afterEach(() => client.close());

it.each([
	["Acropolis Museum", "Μουσείο Ακρόπολης", "athens"],
	["Μουσείο Ακρόπολης", "Μουσείο Ακρόπολης", "athens"],
	["Lefkos Pyrgos", "Λευκός Πύργος", "thessaloniki"],
	["White Tower", "Λευκός Πύργος", "thessaloniki"],
	["Λιμάνι Πειραιά", "Επιβατικός Λιμένας Πειραιά", "piraeus"],
	["metro Keramikos", "Κεραμεικός", "athens"],
	["Δημαρχείο Αθήνας", "Δημαρχείο Αθηνών", "athens"],
	["Karaiskakis stadium", "Γήπεδο Γεώργιος Καραϊσκάκης", "piraeus"],
	["Κουκάκι", "Κουκάκι", "athens"],
	["3ο Δημοτικό Τρικάλων", "3ο & 32ο Δημοτικά Σχολεία", "trikala"],
])("finds %s", async (typed, name, town) => {
	expect((await ask("find_places", { name: typed })).places[0]).toMatchObject({ name, town });
});

it("leads from a place to the streets around it, without a guess of its coordinates", async () => {
	const [{ lat, lon }] = (await ask("find_places", { name: "Acropolis Museum" })).places;
	expect((await ask("streets_in_area", { lat, lon })).stretches.length).toBeGreaterThan(3);
});

it("says how far the nearest mapped street is where none is around the place, and leads there", async () => {
	const [stadium] = (await ask("find_places", { name: "Στάδιο Καραϊσκάκη" })).places;
	expect(stadium.nearest_mapped_street_m).toBeGreaterThan(700);
	expect(stadium.important).toContain("840 m");
	const around = await ask("streets_in_area", { lat: stadium.lat, lon: stadium.lon });
	expect(around.stretches).toHaveLength(0);
	expect(around.nearest_mapped_street?.distance_m).toBeCloseTo(stadium.nearest_mapped_street_m, -1);
	expect((await ask("streets_in_area", { ...stadium.nearest_mapped_street_at, radius_m: 20 })).stretches.length).toBeGreaterThan(0);
	const near = around.nearest_mapped_street;
	expect((await ask("streets_in_area", { lat: near?.lat, lon: near?.lon, radius_m: 20 })).stretches.length).toBeGreaterThan(0);
	const aegina = (await ask("streets_in_area", { lat: 37.7466, lon: 23.4287 })).nearest_mapped_street;
	expect(aegina).toMatchObject({ further_than_m: 3000, about_km: expect.any(Number) });
});

it.each([
	["Aigina", "Aegina"],
	["Αίγινα", "Aegina"],
	["Skiathos", "Skiathos"],
	["Λαύριο", "Lavrio"],
	["Δήμος Πάρου", "Paros"],
	["Municipality of Paros", "Paros"],
	["Σούδα", "Souda"],
	["Βύρωνας", "Vyronas"],
])("says that %s is not on the map, and why, in each tool that takes a town", async (typed, name) => {
	const told = await ask("list_towns", { town: typed });
	expect(told).toMatchObject({
		on_the_map: false,
		not_on_the_map: [{ name, why: { en: expect.stringMatching(/\w/), el: expect.stringMatching(/\p{L}/u) } }],
	});
	const street = await ask("find_street", { town: typed, name: "Ερμού" });
	expect(street.not_on_the_map).toEqual(told.not_on_the_map);
	expect((await ask("find_places", { name: `λιμάνι ${typed}` })).places.length === 0 || typed === "Σούδα").toBe(true);
});

it("names both towns called Naousa, and the town of the same municipality for Souda", async () => {
	expect((await ask("list_towns", { town: "Νάουσα" })).not_on_the_map).toHaveLength(2);
	const [souda] = (await ask("list_towns", { town: "Souda" })).not_on_the_map ?? [];
	expect(souda).toMatchObject({ town_of_the_same_municipality_with_data: "chania", why: { en: expect.stringContaining("only") } });
});

it("knows a town by its other names, and does not choose between several", async () => {
	for (const [typed, town] of [
		["Hania", "chania"],
		["Salonica", "thessaloniki"],
		["Δήμος Πατρέων", "patras"],
		["Irakleio", "irakleio"],
		["Iraklio", "heraklion"],
	]) {
		expect((await ask("list_towns", { town: typed })).towns.map((one) => one.town)).toEqual([town]);
	}
	expect((await ask("list_towns", { town: "Crete" })).note).toContain("several towns");
	expect((await ask("list_towns", { town: "Κουκάκι" })).note).toContain("find_places");
	expect((await ask("find_places", { name: "Χανιά" })).also_a_town_with_data).toEqual(["chania"]);
});

it("lists one kind in one town, and takes no street for a place", async () => {
	const { places, total } = await ask("find_places", { town: "Athens", kind: "metro_station", limit: 100 });
	expect(places).toHaveLength(total);
	expect(places.every(({ kind, town }) => kind === "metro_station" && town === "athens")).toBe(true);
	expect((await ask("find_street", { town: "athens", name: "Κουκάκι" })).note).toContain("find_places");
	expect(await ask("find_places", { name: "Ermou" })).toMatchObject({ total: 0, note: expect.stringContaining("find_street") });
});

it("finds every place by its own name in its town", async () => {
	const [finds, found] = [await file<Finds>("find"), await file<Array<Found>>("found")];
	const lost: Array<string> = [];
	let at = 0;
	for (const [town, kind, count] of finds.groups) {
		for (const end = at + count; at < end; at += 1) {
			const [name] = found[at];
			// one of each ten, because all take a minute
			if (at % 10 === 0 && !placesCalled(finds, { name, town, kind }).some((hit) => hit.at === at)) {
				lost.push(name);
			}
		}
	}
	expect(lost).toEqual([]);
	expect(keysOf("Χανιά")).toEqual(keysOf("Hania"));
});

it.each([
	["Acropolis Musuem", "Μουσείο Ακρόπολης", "athens"],
	["Μουσίο Ακρόπλης", "Μουσείο Ακρόπολης", "athens"],
	["Keramiekos", "Κεραμεικός", "athens"],
	["Monastriaki", "Μοναστηράκι", "athens"],
	["5ο Δημοτικό Σχολείο Θεσσαλνοίκης", "5ο Δημοτικό Σχολείο Θεσσαλονίκης", "thessaloniki"],
])("for the slip in %s offers %s, and does not take it for the answer", async (typed, name, town) => {
	const { places, total, note, did_you_mean } = await ask("find_places", { name: typed });
	expect({ places, total }).toEqual({ places: [], total: 0 });
	expect(note).toContain("Do not take one for the answer");
	expect(did_you_mean?.places?.[0]).toMatchObject({ name, town, lat: expect.any(Number) });
});

it("offers the nearest town for a slip, with data or not on the map, and nothing for a name that is like no other", async () => {
	expect((await ask("find_places", { name: "Athnes" })).did_you_mean).toEqual({
		towns_with_data: [{ town: "athens", name: "Athens", name_el: "Αθήνα" }],
	});
	expect((await ask("list_towns", { town: "Skiatos" })).did_you_mean?.towns_not_on_the_map?.[0].name).toBe("Skiathos");
	expect((await ask("find_street", { town: "Thesalonkii", name: "Tsimiski" })).did_you_mean?.towns_with_data?.[0].town).toBe(
		"thessaloniki",
	);
	for (const name of ["Xyzzyq", "Tsimiski"]) {
		expect((await ask("find_places", { name })).did_you_mean).toBeUndefined();
	}
});

it("finds a neighbourhood that has just the name of its town, when no town is called just that", async () => {
	expect((await ask("find_places", { name: "Καματερό" })).places[0]).toMatchObject({ name: "Καματερό", kind: "neighbourhood" });
});

it("puts the town that is spelt as it was typed first, of two that sound the same", async () => {
	const here = await ask("list_towns", { town: "Πύλη" });
	expect(here.towns[0].town).toBe("pyli");
	expect(here.sounds_the_same_and_is_not_on_the_map).toMatchObject([{ name_el: "Πυλί", town_of_the_same_municipality_with_data: "kos" }]);
	expect(await ask("list_towns", { town: "Πυλί" })).toMatchObject({ on_the_map: false, not_on_the_map: [{ name_el: "Πυλί" }] });
	const order = async (name: string) => Object.keys(await ask("find_places", { name })).filter((key) => key.startsWith("also_a_town"));
	expect(await order("Πύλη")).toEqual(["also_a_town_with_data", "also_a_town_that_is_not_on_the_map"]);
	expect(await order("Πυλί")).toEqual(["also_a_town_that_is_not_on_the_map", "also_a_town_with_data"]);
	expect((await ask("list_towns", { town: "Ηρακλειά" })).not_on_the_map?.[0].name_el).toBe("Ηρακλειά");
});

it("offers the place for a slip also when a town that is not on the map has a word of its name", async () => {
	const { on_the_map, did_you_mean, not_on_the_map } = await ask("find_places", { name: "Πλατεία Αγίας Παρακσευής" }); // Αγιά is a town
	expect(on_the_map).toBeUndefined();
	expect(did_you_mean?.places?.[0].name).toBe("Πλατεία Αγίας Παρασκευής");
	expect(not_on_the_map?.[0].name_el).toBe("Αγιά");
	expect(await ask("find_places", { name: "λιμάνι Αίγινας" })).toMatchObject({
		on_the_map: false,
		not_on_the_map: [{ name_el: "Αίγινα" }],
	});
});
