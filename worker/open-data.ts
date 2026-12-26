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
}

interface Text {
	en: string;
	el: string;
}
type Allowed = "yes" | "no" | "not stated";
export interface Town {
	name: Text;
	bounds: [south_west: [number, number], north_east: [number, number]];
	coverage: Text;
	stretches: number;
	length_km: number;
	known_km: { sidewalk_on_a_side: number; road: number; planned: number };
	widths: Array<Pick<Width, "part" | "state" | "kind"> & { stretches: number }>;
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

async function read<T>(url: string): Promise<T | undefined> {
	const response = await env.ASSETS.fetch(url);
	if (response.ok && response.headers.get("Content-Type")?.startsWith("application/json")) {
		return response.json<T>();
	}
	await response.body?.cancel();
	if (response.ok || response.status === 404) {
		// the assets of the tests answer with the page when there is no such file
		return undefined;
	}
	throw new Error(`${url} answered ${response.status}`);
}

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

const column = (lon: number) => Math.floor(((lon + 180) / 360) * 2 ** ZOOM);
const row = (lat: number) => Math.floor(((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * 2 ** ZOOM);
export const tileOf = ([lon, lat]: Point): string => `${column(lon)}/${row(lat)}`;

export async function readTiles(names: Array<string>): Promise<Array<Stretch>> {
	const tiles = await Promise.all(names.map((name) => read<{ stretches: Array<Stretch> }>(`${BASE}tiles/${ZOOM}/${name}.json`)));
	return tiles.flatMap((tile) => tile?.stretches ?? []);
}

export interface Box {
	south: number;
	west: number;
	north: number;
	east: number;
}

/** Every stretch whose line may touch the box, once. */
export async function readBox({ south, west, north, east }: Box): Promise<Array<Stretch>> {
	const names: Array<string> = [];
	for (let x = column(west); x <= column(east); x += 1) {
		for (let y = row(north); y <= row(south); y += 1) {
			names.push(`${x}/${y}`);
		}
	}
	return [...new Map((await readTiles(names)).map((stretch) => [stretch.id, stretch])).values()];
}
