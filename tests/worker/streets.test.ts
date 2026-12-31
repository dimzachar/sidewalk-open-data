import { env, exports } from "cloudflare:workers";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { afterEach, beforeEach, expect, it } from "vite-plus/test";
import type { StreetNames } from "../../worker/open-data.ts";
import { nearestNames, streetsCalled } from "../../worker/streets.ts";

const SITE = "https://map.example";
let visitor = 0;
let client: Client;

interface Answer {
	street?: string;
	names?: Array<string>;
	names_in_latin_letters?: Array<string>;
	did_you_mean?: { names: Array<string> };
	other_streets_that_fit?: { names: Array<string>; found: number };
	left_out?: string;
	stretches?: Array<object>;
}
async function street(town: string, name: string): Promise<Answer> {
	const { content, isError } = await client.callTool({ name: "find_street", arguments: { town, name } });
	const [part] = content;
	const body: Answer = isError ? {} : JSON.parse(part.type === "text" ? part.text : "");
	return body;
}
const file = async (town: string) => (await env.ASSETS.fetch(`${SITE}/ask/streets/${town}.json`)).json<StreetNames>();

beforeEach(async () => {
	visitor += 1;
	client = new Client({ name: "test", version: "1" }, { versionNegotiation: { mode: "auto" } });
	const send = (request: Request | string | URL, init?: RequestInit) => {
		const asked = new Request(request, init);
		asked.headers.set("CF-Connecting-IP", `192.0.2.${visitor}`);
		return exports.default.fetch(asked);
	};
	await client.connect(new StreamableHTTPClientTransport(new URL(`${SITE}/mcp`), { fetch: send }));
});
afterEach(() => client.close());

it.each([
	["athens", "Ermou", "Ερμού"],
	["athens", "Ermou street", "Ερμού"],
	["athens", "οδός Ερμού", "Ερμού"],
	["athens", "Eleftheriou Venizelou", "Ελευθερίου Βενιζέλου"],
	["athens", "Leoforos Alexandras", "Αλεξάνδρας"],
	["thessaloniki", "Tsimiski", "Ιωάννη Τσιμισκή"],
	["athens", "Alexandras Ave", "Αλεξάνδρας"],
	["athens", "Ermou St", "Ερμού"],
	["athens", "Ermou Str. 5", "Ερμού"],
	["chaidari", "Str. Karaiskaki", "Στρ. Καραϊσκάκη"], // the general, and not the street Καραϊσκάκη
	["patras", "Kon/nou Dimara", "Κων/νου Δημαρά"], // as the site writes it in English
	["chania", "Volani St.", "Βολάνη Στ."],
	["Θεσ/νίκη", "Αριστοτέλους", "Αριστοτέλους"],
	["Ηράκλειο Κρήτης", "25ης Αυγούστου", "25ης Αυγούστου"],
	["Patra, Achaia", "Korinthou", "Κορίνθου"],
])("in %s finds %s", async (town, name, found) => {
	const answer = await street(town, name);
	expect(answer.street).toBe(found);
	expect(answer.stretches?.length).toBeGreaterThan(0);
});

it("lists the streets when several fit, and names the others beside the one with just that name", async () => {
	const many = await street("athens", "agiou");
	expect(many.street).toBeUndefined();
	expect(many.names?.length).toBeGreaterThan(5);
	expect(many.names_in_latin_letters).toHaveLength(many.names?.length ?? 0);
	const names = streetsCalled(await file("athens"), "Venizelou").found;
	expect(names.length).toBeGreaterThan(1);
	const venizelou = await street("athens", "Venizelou");
	expect(venizelou.names ?? venizelou.other_streets_that_fit?.names).toContain("Ελευθερίου Βενιζέλου");
});

it("offers the nearest names for a slip, and never takes one for the answer", async () => {
	const slip = await street("athens", "Panepistimuo");
	expect(slip.street).toBeUndefined();
	expect(slip.did_you_mean?.names).toContain("Πανεπιστημίου");
	expect((await street("athens", "Πατισίων")).did_you_mean?.names ?? (await street("athens", "Πατισίων")).street).toContain("Πατησίων");
	expect(await street("athens", "qqqq")).toEqual({});
});

it("finds a street with its neighbourhood behind it, and says that the answer is about the whole street", async () => {
	for (const [typed, found] of [
		["Φωκίωνος Νέγρη Κυψέλη", "Φωκίωνος Νέγρη"],
		["Ermou 5 Monastiraki", "Ερμού"],
		["Ιπποκράτους Εξάρχεια", "Ιπποκράτους"],
	]) {
		expect(await street("athens", typed)).toMatchObject({ street: found, neighbourhood: expect.stringContaining("whole street") });
	}
	expect(await street("athens", "Ερμού")).not.toHaveProperty("neighbourhood");
	expect(streetsCalled(await file("athens"), "Πλατεία Qqqq").found).toEqual([]);
});

it("leaves out a house number, and says so", async () => {
	expect(await street("athens", "Akadimias 12")).toMatchObject({ street: "Ακαδημίας", left_out: expect.stringContaining("12") });
});

it("finds every street of some towns by its whole name in Latin letters and in Greek capitals", async () => {
	for (const town of ["chania", "piraeus", "lamia"]) {
		const names = await file(town);
		const lost = names.streets.filter(([name, latin]) =>
			[latin, name.toUpperCase()].some((typed) => !streetsCalled(names, typed).found.some((one) => one.name === name && one.full)),
		);
		expect(lost.map(([name]) => name)).toEqual([]);
		expect(nearestNames(names, "zzzzzzz")).toEqual([]);
	}
});
