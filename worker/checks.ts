import { env } from "cloudflare:workers";
import town from "./town-pages.json" with { type: "json" };

const CITY = "https://gis.dimosagn.gr/geoserver/agnvec/wfs?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=agnvec:";
/** Municipal layers the dataset is made from. A new count means there is newer data to fetch. */
export const LAYERS = [
	"roa_pol_odiko_diktyo_entos_oikismon",
	"roa_pol_odiko_diktyo_ektos_oikismon",
	"roa_pol_pezodromos",
	"epo_lin_poleodomiki_grammi",
	"edu_poi_scholikes_monades",
	"cprot_las_choroi_parochis_ygeias",
	"ugs_lin_diadromi_tyflon",
];
/** The layer of another town, counted the same way. */
export const CHALANDRI =
	"https://services.chalandri.gr/geoserver/ows?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=Dimos_Chalandriou:sw_walkability";
/** The street and ramp layers of Chania. */
export const CHANIA =
	"https://gisservices.chania.gr/geoserver/wfs?service=WFS&version=1.1.0&request=GetFeature&resultType=hits&typeName=chaniavec:";
/** Pages the map sends its readers to. Those of the towns are under "pages" in data/towns/<town>.json. */
export const PAGES: Record<string, string> = {
	"mobility plan": "https://www.agiosnikolaos.gr/svak-agiou-nikolaou/",
	"NTUA thesis": "https://dspace.lib.ntua.gr/xmlui/handle/123456789/3323",
	...town.pages,
};

/** Requests to other sites that Cloudflare's free plan allows while the Worker answers one request. Each redirect counts as one. */
export const FREE_FETCHES = 50;
const REDIRECTS = 4;
/** Sources looked at in one request. No more than the six connections a Worker may have open, or a slow site makes the others wait until their time is up. */
const BATCH = 6;
/** Says what is asking. Some sites refuse a request that does not. */
const HEADERS = { "User-Agent": "SidewalkSourceCheck/1.0 (automated nightly check that a source is online)", Accept: "*/*" };

async function get(address: string): Promise<Response> {
	const signal = AbortSignal.timeout(20_000);
	let url = address;
	for (let asked = 0; asked <= REDIRECTS; asked += 1) {
		// one after the other, because each depends on the answer before it
		const response = await fetch(url, { signal, headers: HEADERS, redirect: "manual" });
		if (response.ok) {
			return response;
		}
		await response.body?.cancel();
		const next = response.headers.get("Location");
		if (response.status < 300 || response.status > 399 || !next) {
			throw new Error(`answered ${response.status}`);
		}
		url = new URL(next, url).href;
	}
	throw new Error(`redirected more than ${REDIRECTS} times`);
}

async function count(url: string): Promise<string> {
	const found = /numberOfFeatures="(\d+)"/.exec(await (await get(url)).text());
	if (!found?.[1]) {
		throw new Error("gave no count");
	}
	return `${found[1]} features`;
}

/** data.europa.eu answers 200 for a dataset that does not exist too. Its catalogue answers 404. */
const EUROPA = "https://data.europa.eu/data/datasets/";
const CATALOGUE = "https://data.europa.eu/api/hub/search/datasets/";

async function open(url: string): Promise<string> {
	await (await get(url.replace(EUROPA, CATALOGUE))).body?.cancel();
	return "online";
}

/** Remember the state of one thing. A failure keeps the last known value, so an outage never looks like a change. */
export async function note(name: string, look: () => Promise<string>): Promise<void> {
	let value: string | null = null;
	let problem: string | null = null;
	try {
		value = await look();
	} catch (error) {
		problem = error instanceof Error ? error.message : String(error);
	}
	await env.REPORTS.prepare(
		`INSERT INTO checks (name, value, checked_at, failing_since, problem) VALUES (?1, ?2, ?4, iif(?3 IS NULL, NULL, ?4), ?3)
		 ON CONFLICT DO UPDATE SET checked_at = ?4, problem = ?3,
			failing_since = iif(?3 IS NULL, NULL, coalesce(failing_since, ?4)),
			previous = iif(?2 IS NOT NULL AND value IS NOT NULL AND ?2 <> value, value, previous),
			changed_at = iif(?2 IS NOT NULL AND value IS NOT NULL AND ?2 <> value, ?4, changed_at),
			value = coalesce(?2, value)`,
	)
		.bind(name, value, problem, new Date().toISOString())
		.run();
}

/** Every source with how to look at it. One that cannot be looked at is noted without asking, so it never looks like an outage. */
const UNCHECKED: Record<string, string> = town.unchecked;
const SOURCES: Array<[name: string, look: () => Promise<string>]> = [
	...LAYERS.map((layer): [string, () => Promise<string>] => [`layer ${layer}`, () => count(CITY + layer)]),
	["layer Chalandri sw_walkability", () => count(CHALANDRI)],
	["layer Chania streets", () => count(`${CHANIA}svak_lin_net_road_study_area`)],
	["layer Chania ramps", () => count(`${CHANIA}svak_lin_rampes_amea`)],
	...Object.entries(PAGES).map(([name, url]): [string, () => Promise<string>] => {
		const why = UNCHECKED[name];
		return [`page ${name}`, why ? async () => `can't be checked automatically: ${why}` : () => open(url)];
	}),
];
/** How many requests it takes to look at every source. .github/workflows/nightly.yml sends them. */
export const BATCHES = Math.ceil(SOURCES.length / BATCH);

/** Look at one part of the sources. The first batch is 1. */
export async function runChecks(batch: number): Promise<void> {
	await Promise.all(SOURCES.slice((batch - 1) * BATCH, batch * BATCH).map(([name, look]) => note(name, look)));
}
