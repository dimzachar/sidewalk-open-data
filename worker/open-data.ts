import { env } from "cloudflare:workers";

/**
 * Reads the open dataset that scripts/build_open_data.py writes to /data/v1/. Those files are all that the MCP server can see:
 * nothing here touches the databases with the reports of visitors.
 */
const BASE = "https://assets.local/data/v1/"; // the binding looks at the path only
const ZOOM = 16;

export type State = "known" | "none" | "unknown" | "not applicable";
export type Side = "left" | "right";
export type Point = [lon: number, lat: number];

/** One published figure. An open end is null. */
export interface Width {
	part: "sidewalk" | "sidewalk_at_obstacles" | "road" | "street" | "between_buildings";
	side?: Side | null;
	state: "existing" | "planned";
	kind: "surveyed" | "study" | "outline" | "property_lines" | "city_plan" | "proposal" | "openstreetmap" | "estimated";
	figure: "single" | "span" | "class" | "none";
	min_m?: number | null;
	max_m?: number | null;
	source: string;
}

/** What a source records on one sidewalk beside its width. What is left out is unknown. */
export interface Marks {
	/** Kinds of things in the way. ["none"]: every kind was looked for, and none was marked. */
	in_the_way?: Array<string>;
	/** The same with their metres from the first point of the line, where the source is that exact. */
	places?: Array<[kind: string, from: number, to?: number]>;
	guide_path?: "whole" | "part" | "present" | "none";
	condition?: "poor" | "fair" | "good" | "works" | "worn" | "good_with_obstacles";
	ramps?: "none" | "not_to_standard" | "present" | "to_standard";
	/** Vehicles that stood illegally on the sidewalk. One count is of a whole side of a block: every stretch along it has it, with the same count_id. */
	parked_on_sidewalk?: { vehicles: number; count_id: string };
}

/** A ramp, crossing or the like, at a place of its own. What the source does not say is left out. */
export interface Feature {
	town: string;
	feature_id: string;
	feature: "crossing" | "ramp" | "steps" | "kerb" | "guide_path";
	streets?: Array<string>;
	stretch_ids: Array<string>;
	setting?: string;
	ramps?: "both_ends" | "one_end" | "none";
	condition?: string;
	rating?: string;
	source: string;
	lat: number;
	lon: number;
}

export interface Stretch {
	id: string;
	town: string;
	street_name?: string | null;
	road_class?: string | null;
	on_foot?: string | null;
	length_m: number;
	left_faces?: string | null;
	right_faces?: string | null;
	sidewalk_left: State;
	sidewalk_right: State;
	road: State;
	planned: State;
	line: Array<Point>;
	widths: Array<Width>;
	/** The municipality that the stretch really lies in, only where that is the one next door to the town. The figures of the town leave it out. */
	lies_in?: string;
	lies_in_el?: string;
	/** The month by which the sidewalks were rebuilt after the widths were recorded, whether the source says that it was here, and its address. The widths are then from before. */
	rebuilt_by?: string;
	rebuilt_part?: string;
	rebuilt_source?: string;
	/** "narrower" and "wider" where the source does not say which sidewalk is on which side. */
	marks?: Partial<Record<Side | "narrower" | "wider", Marks>>;
}

interface Text {
	en: string;
	el: string;
}
type Allowed = "yes" | "no" | "not stated";
export interface Totals {
	stretches: number;
	length_km: number;
	known_km: { sidewalk_on_a_side: number; road: number; planned: number };
	widths: Array<Pick<Width, "part" | "state" | "kind"> & { stretches: number }>;
	marks?: Array<{
		subject: "in_the_way" | "guide_path" | "condition" | "ramps" | "parked_on_sidewalk";
		extents: Array<"side" | "place" | "length">;
		stretches: number;
		sides: number;
		found_on_sides: number;
		/** Of parked_on_sidewalk: all vehicles, and the sides of blocks where they stood, each counted once. */
		vehicles?: number;
		counts?: number;
		date: string | null;
		source: string;
	}>;
}
/** The totals are of all stretches in the town's file. */
export interface Town extends Totals {
	name: Text;
	bounds: [south_west: [number, number], north_east: [number, number]];
	coverage: Text;
	/** Only where some stretches lie in the municipality next door: the totals without them, as the site gives them, and where they lie. */
	without_next_municipality?: Totals;
	next_municipality?: Array<{ lies_in: string; lies_in_el: string; stretches: number; length_km: number }>;
	/** What the map shows of this town and this dataset leaves out. */
	only_on_the_map?: Array<Text & { subject: string }>;
	features?: Array<{ feature: Feature["feature"]; count: number; date_from: string | null; date_to: string | null; source: string }>;
	/** How far the municipality's accessibility plan is by the source that was found. nothing_found is about the search, not the municipality. */
	accessibility_plan: {
		state: "approved" | "drafted" | "consultation" | "preparation" | "funding" | "unconfirmed" | "nothing_found";
		known: Text;
		source_kind: "municipality" | "news_report" | "municipalities_union" | "other" | null;
		source_read: "page" | "title" | "earlier_copy" | "not_opened_again" | null;
		url: string | null;
		seen: string;
	};
	/** What the municipality's own plan says about its sidewalks, and what that counts. Not a figure of this dataset. */
	own_finding?: {
		statement: Text;
		plan: Text;
		page: string;
		published: string;
		published_from: "plan" | "file";
		counts: Text;
		url: string;
	};
	licence: string | null;
	commercial_use: Allowed;
	changes_allowed: Allowed;
	terms: Text;
	terms_url: string | null;
	credit: Text;
}

export interface Source {
	title: string;
	url: string;
	published: string | null;
	method: Text;
}

export interface Index {
	towns: Record<string, Town>;
	sources: Record<string, Source>;
}

type Streets = Record<string, { tiles: Array<string>; ids: Array<string> }>;
export interface Place {
	kind: string;
	name: string;
	source: string;
	xy: Point;
}

type Range = Required<Pick<Width, "min_m" | "max_m">>;
/** The streets of a town by one kind of width, from scripts/build_narrowest.py. */
export interface Ranking extends Pick<Width, "part" | "state" | "kind"> {
	sources: Array<string>;
	streets_ranked: number;
	streets_only_missing: number;
	classes: Array<Range & { streets: number }>;
	streets: Array<{
		place: number;
		/** null where the terms of the name keep it apart from the widths. The list of streets has it, by the id. */
		street_name: string | null;
		id: string;
		typical: Range;
		narrowest: Range;
		as_narrow_m: number;
		read_m: number;
		missing_m: number;
		unread_m: number;
		lat: number;
		lon: number;
	}>;
}

async function open(url: string, headers?: HeadersInit): Promise<Response | undefined> {
	const response = await env.ASSETS.fetch(url, { headers });
	if (response.status === 304 || (response.ok && response.headers.get("Content-Type")?.startsWith("application/json"))) {
		return response;
	}
	await response.body?.cancel();
	if (response.ok || response.status === 404) {
		// the assets of the tests answer with the page when there is no such file
		return undefined;
	}
	throw new Error(`${url} answered ${response.status}`);
}

const read = async <T>(url: string): Promise<T | undefined> => (await open(url))?.json<T>();

/** The files change only with a new version of the Worker, so what has been read once stays right. */
function once<T>(): (url: string) => Promise<T | undefined> {
	const kept = new Map<string, T>();
	return async (url) => {
		const found = kept.get(url) ?? (await read<T>(url));
		if (found !== undefined) {
			kept.set(url, found);
		}
		return found;
	};
}
const indexes = once<Index>();
const streetLists = once<Streets>();
const rankings = once<{ least_read_m: number; lists: Array<Ranking> }>();
const placeLists = once<Array<Place>>();

export async function readIndex(): Promise<Index> {
	const index = await indexes(`${BASE}index.json`);
	if (!index) {
		throw new Error("the dataset is missing");
	}
	return index;
}

export const readStreets = async (town: string): Promise<Streets> => (await streetLists(`${BASE}streets/${town}.json`)) ?? {};
export const readRankings = async (town: string): Promise<{ least_read_m: number; lists: Array<Ranking> }> =>
	(await rankings(`${BASE}narrowest/${town}.json`)) ?? { least_read_m: 0, lists: [] };
export const readPlaces = async (): Promise<Array<Place>> => (await placeLists("https://assets.local/places.json")) ?? [];

/** A list of worst streets, in one language, as /worst/<town> shows it. */
export interface Worst {
	name: string;
	title: string;
	rule: string;
	measured: string;
	limits: Array<string>;
	sources: Array<string>;
	rows: Array<{ name: string; latin: string; bad: number; none: number; widths: string; href: string }>;
}
/** One school, health service or bus stop, as its page has it. */
export interface Spot {
	name: string | null;
	latin: string | null;
	at: [lat: number, lon: number];
	/** The municipality next door in which it stands. */
	next?: Text;
	by?: string;
	stop?: [street: string | Text | null, widths: number];
	metres: [bad: number, without: number, fine: number, unknown: number];
	streets: Array<[name: string | Text | null, metres: number, without: number, widths: number, at: string]>;
	sources: Array<number>;
}
export interface Spots {
	page: string;
	near: number;
	limit: number;
	name: Text;
	say: Text;
	/** Whether the source tells where a sidewalk is missing. */
	says_none: boolean;
	limits: Record<Language, Array<string>>;
	credit: Text;
	sources: Array<Text & { url: string; year: string }>;
	widths: Array<Text>;
	/** The words to find each place by: of its Greek name, in Latin letters, and of the streets beside it. */
	finds: Array<[name: Array<string>, latin: Array<string>, beside: Array<string>]>;
	/** The places, still as text: reading those of all Athens as JSON would take most of the 10 ms. */
	lines: Array<string>;
}
export type Language = keyof Text;
export type Kind = "school" | "health" | "bus_stop";

// What the pages of the worst streets and of one school, hospital or stop say, from scripts/build_ask.py.
const ASK = "https://assets.local/ask/";
const askIndexes = once<AskIndex>();
const worstLists = once<Record<Language, Worst>>();
const spotLists = new Map<string, Spots>();
/** The files of the streets without a name, as text: the number of the words for each stretch, then the words in each language. */
const unnamedLists = new Map<string, Array<string>>();

/** Says where a stretch without a name is, in the words of the pages: "Unnamed street between A and B". */
export async function readUnnamed(town: string, language: Language): Promise<(id: string) => string | undefined> {
	const url = `${ASK}unnamed/${town}.json`;
	const lines = unnamedLists.get(url) ?? (await (await open(url))?.text())?.split("\n");
	if (!lines) {
		return () => undefined;
	}
	unnamedLists.set(url, lines);
	// only the line of this language is read as JSON
	const [numbers, words] = await Promise.all([
		parsed<Record<string, number | undefined>>(lines[1].replace(/,$/, "")),
		parsed<Array<string>>(lines[language === "en" ? 2 : 3].replace(/,$/, "")),
	]);
	return (id) => {
		const at = numbers[id];
		return at === undefined ? undefined : words[at];
	};
}

/** question: the towns whose report has a question for the municipal council, and how many of their districts have a proposal of their own. */
interface AskIndex extends Record<Kind | "worst", Array<string>> {
	site: string;
	question: Record<string, number | undefined>;
}
export async function readAskIndex(): Promise<AskIndex> {
	const index = await askIndexes(`${ASK}index.json`);
	if (!index) {
		throw new Error("the lists of bad streets are missing");
	}
	return index;
}
// both only for a town that is in the index
export const readWorst = async (town: string): Promise<Record<Language, Worst> | undefined> => worstLists(`${ASK}worst/${town}.json`);
export async function readSpots(kind: Kind, town: string): Promise<Spots | undefined> {
	const url = `${ASK}${kind}/${town}.json`;
	const kept = spotLists.get(url);
	const file = kept ? undefined : await open(url);
	if (!file) {
		return kept;
	}
	const [head, ...lines] = (await file.text()).trimEnd().split("\n");
	const spots = { ...(await parsed<Omit<Spots, "lines">>(`${head.slice(0, head.lastIndexOf(","))}}`)), lines: lines.slice(0, -1) };
	spotLists.set(url, spots);
	return spots;
}
export const readSpot = async ({ lines }: Spots, at: number): Promise<Spot> => parsed<Spot>(lines[at].replace(/,$/, ""));

const column = (lon: number) => Math.floor(((lon + 180) / 360) * 2 ** ZOOM);
const row = (lat: number) => Math.floor(((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * 2 ** ZOOM);
export const tileOf = ([lon, lat]: Point): string => `${column(lon)}/${row(lat)}`;

// Map squares lie several in one file, one stretch to a line: pack_squares() in scripts/build_open_data.py writes them and says how.
const PACKS = "https://assets.local/squares/";
const packLists = once<Array<string>>();

/** The address of the file that holds a square, or nothing where no street is. */
async function packOf(name: string): Promise<string | undefined> {
	const packs = await packLists(`${PACKS}index.json`);
	if (!packs) {
		throw new Error("the map squares are missing");
	}
	const [x, y] = name.split("/").map(Number);
	for (let up = 0; up < ZOOM; up += 1) {
		const pack = `${ZOOM - up}-${x >> up}-${y >> up}`;
		if (packs.includes(pack)) {
			return `${PACKS}${pack}.json`;
		}
	}
	return undefined;
}

const parsed = async <T>(text: string): Promise<T> => new Response(text).json<T>();

/** The stretches of some squares of one file, each once and still as text: reading all of the file as JSON would cost much more time. */
async function linesOf(pack: string, names: Array<string>): Promise<Array<string>> {
	const [head, ...lines] = pack.split("\n");
	const { tiles } = await parsed<{ tiles: Record<string, Array<number> | undefined> }>(`${head.slice(0, head.lastIndexOf(","))}}`);
	const wanted = new Set(names.flatMap((name) => tiles[name] ?? []));
	return [...wanted].map((at) => lines[at].replace(/,$/, ""));
}

export async function readTiles(names: Array<string>): Promise<Array<Stretch>> {
	const packs = new Map<string, Array<string>>();
	for (const name of names) {
		const pack = await packOf(name);
		if (pack) {
			packs.set(pack, [...(packs.get(pack) ?? []), name]);
		}
	}
	const found = await Promise.all(
		[...packs].map(async ([pack, inside]) => {
			const file = await open(pack);
			return file ? linesOf(await file.text(), inside) : [];
		}),
	);
	return parsed<Array<Stretch>>(`[${found.flat().join(",")}]`);
}

/** /data/v1/tiles/16/<x>/<y>.json, as promised to other people's programs: the same text and headers as a file of its own would have. */
export async function serveTile(request: Request, pathname: string): Promise<Response> {
	const name = /^\/data\/v1\/tiles\/16\/(\d{1,5}\/\d{1,5})\.json$/.exec(pathname)?.[1];
	const pack = name && (request.method === "GET" || request.method === "HEAD") ? await packOf(name) : undefined;
	const known = request.headers.get("If-None-Match");
	const file = pack ? await open(pack, known ? { "If-None-Match": known } : undefined) : undefined;
	if (!name || !file) {
		return env.ASSETS.fetch(request); // the page for a wrong address
	}
	const headers = new Headers(file.headers); // with the ETag of the file it lies in
	headers.delete("Content-Length");
	headers.set("Access-Control-Allow-Origin", "*");
	if (file.status === 304) {
		return new Response(null, { status: 304, headers });
	}
	const lines = await linesOf(await file.text(), [name]);
	if (lines.length === 0) {
		return env.ASSETS.fetch(request); // a square without streets, beside some that have them
	}
	return new Response(`{"stretches":[\n${lines.join(",\n")}\n]}`, { headers });
}

export interface Box {
	south: number;
	west: number;
	north: number;
	east: number;
}

/** The map squares that a box touches. */
function squaresOf({ south, west, north, east }: Box): Array<string> {
	const names: Array<string> = [];
	for (let x = column(west); x <= column(east); x += 1) {
		for (let y = row(north); y <= row(south); y += 1) {
			names.push(`${x}/${y}`);
		}
	}
	return names;
}

/** Every ramp, crossing and the like in the squares of a box, each once. */
export async function readFeatures(box: Box): Promise<Array<Feature>> {
	const files = await Promise.all(
		squaresOf(box).map(async (name) => read<{ features: Array<Feature> }>(`${BASE}features/${ZOOM}/${name}.json`)),
	);
	return files.flatMap((file) => file?.features ?? []);
}

/** Every stretch whose line may touch the box, once. */
export async function readBox(box: Box): Promise<Array<Stretch>> {
	return [...new Map((await readTiles(squaresOf(box))).map((stretch) => [stretch.id, stretch])).values()];
}

/** The names of all places, from scripts/ask_places.py. The places of each group follow each other in names, and in the file of what is told of them. */
export interface Finds {
	kinds: Record<string, Array<string>>;
	towns: Record<string, Array<string>>;
	groups: Array<[town: string, kind: string, places: number]>;
	names: Array<string>;
}
export type Found = [
	name: string,
	latin: string,
	lat: number,
	lon: number,
	metres_to_a_street: number,
	there: [lat: number, lon: number],
	district: number,
	municipality: Text | 0,
];
/** What a name can mean that is a town: one with data, or one that is not on the map and why. */
export interface TownNames {
	known: Record<string, Array<string> | undefined>;
	missing: Record<string, Array<number> | undefined>;
	/** Places that sound like a town with data and are spelt another way, as Πυλί on Kos beside Πύλη. */
	beside: Record<string, Array<number> | undefined>;
	places: Array<[en: string, el: string, municipality: string]>;
	of: Record<string, [name: [string, string], why: [string, string], page: string, town?: string]>;
	/** The words of a region as they sound, and its towns with data, as in "Ηράκλειο Κρήτης". */
	regions: Array<[words: string, towns: Array<string>]>;
}
/** The streets of a town by every name that they can be asked for, from scripts/ask_places.py. */
export interface StreetNames {
	town: Array<string>;
	regions: Array<string>;
	areas: Array<string>;
	streets: Array<
		[name: string, latin: string, words: string, heard: string, hundreds_of_metres: number, cut: Array<number>, second?: string]
	>;
}
const streetNames = once<StreetNames>();
export const readStreetNames = async (town: string): Promise<StreetNames> =>
	(await streetNames(`${ASK}streets/${town}.json`)) ?? { town: [], regions: [], areas: [], streets: [] };
const findLists = once<Finds>();
const townNames = once<TownNames>();
const wordLists = once<Record<string, string>>();
const needed = async <T>(file: Promise<T | undefined>, what: string): Promise<T> => {
	const found = await file;
	if (found === undefined) {
		throw new Error(`${what} are missing`);
	}
	return found;
};
export const readFinds = async (): Promise<Finds> => needed(findLists(`${ASK}find.json`), "the names of the places");
export const readTownNames = async (): Promise<TownNames> => needed(townNames(`${ASK}towns.json`), "the names of the towns");
/** Every word of find.json as it sounds, with the ways it is written. */
export const readWords = async (): Promise<Record<string, string>> => needed(wordLists(`${ASK}words.json`), "the words of the names");

/** Files of which only some lines are read as JSON. */
const byLine = new Map<string, Array<string>>();
async function readLines(name: string): Promise<Array<string>> {
	const lines = byLine.get(name) ?? (await (await open(`${ASK}${name}.json`))?.text())?.split("\n");
	if (!lines) {
		throw new Error(`${name} is missing`);
	}
	byLine.set(name, lines);
	return lines;
}
/** What is told of some places, by their numbers. */
export async function readFound(at: Array<number>): Promise<Array<Found>> {
	const lines = await readLines("found");
	return parsed<Array<Found>>(`[${at.map((i) => lines[i + 1].replace(/,$/, "")).join(",")}]`);
}

const FINE = 18; // as ZOOM in scripts/ask_places.py
const AROUND = 4; // so many map squares fit in the 10 ms
/** The stretches that may be the nearest to a point where no street is, up to so many metres away, or none. Few squares are read: near.json tells which small ones have a street. */
export async function readNearest(lat: number, lon: number, most: number): Promise<Array<Stretch>> {
	const lines = await readLines("near");
	const first = Number.parseInt(lines[0].slice(1), 10);
	const phi = (lat * Math.PI) / 180;
	const side = (40_075_017 * Math.cos(phi)) / 2 ** FINE;
	const x = ((lon + 180) / 360) * 2 ** FINE;
	const y = ((1 - Math.asinh(Math.tan(phi)) / Math.PI) / 2) * 2 ** FINE;
	const reach = Math.ceil(most / side);
	const cells: Array<{ x: number; y: number; from: number; to: number }> = [];
	for (let row_ = Math.floor(y) - reach; row_ <= Math.floor(y) + reach; row_ += 1) {
		const line = lines[row_ - first + 1];
		if (row_ < first || !line?.startsWith("[")) {
			continue;
		}
		let at = 0;
		for (const step of line.slice(1, line.indexOf("]")).split(",")) {
			at += Number(step);
			if (at && Math.abs(at - x) <= reach + 1) {
				const [dx, dy] = [Math.max(at - x, x - at - 1, 0), Math.max(row_ - y, y - row_ - 1, 0)];
				cells.push({
					x: at,
					y: row_,
					from: Math.hypot(dx, dy) * side,
					to: Math.hypot(Math.max(Math.abs(at - x), Math.abs(at + 1 - x)), Math.max(Math.abs(row_ - y), Math.abs(row_ + 1 - y))) * side,
				});
			}
		}
	}
	const sure = Math.min(...cells.map(({ to }) => to));
	const near = cells.filter(({ from }) => from <= Math.min(sure, most)).toSorted((a, b) => a.from - b.from);
	const up = FINE - ZOOM;
	return readTiles([...new Set(near.map((cell) => `${cell.x >> up}/${cell.y >> up}`))].slice(0, AROUND));
}
