import { env } from "cloudflare:workers";
import { createMcpHandler, McpServer } from "@modelcontextprotocol/server";
import { z } from "zod";
import { matching, option, shown as spotShown } from "./bad-streets.ts";
import type { Metres } from "./geometry.ts";
import { RULES, boxAround, distance, flat, middle, nearest, scale, suggestions, today, touches } from "./geometry.ts";
import { visitorOf } from "./limits.ts";
import type { Feature, Language, Marks, Ranking, Stretch, Totals, Town, Width } from "./open-data.ts";
import {
	readAskIndex,
	readBox,
	readFeatures,
	readFinds,
	readFound,
	readIndex,
	readNearest,
	readPlaces,
	readRankings,
	readSpot,
	readSpots,
	readStreetNames,
	readStreets,
	readTiles,
	readTownNames,
	readWords,
	readUnnamed,
	readWorst,
	tileOf,
} from "./open-data.ts";
import { nearestPlaces, nearestTowns } from "./nearest.ts";
import { keysOf, placesCalled, spellings, told as placeTold } from "./places.ts";
import type { Street } from "./streets.ts";
import { nearestNames, streetsCalled } from "./streets.ts";

// A tile is at least 455 m wide in Greece, so such an area lies in four at most. Reading more would not fit in the 10 ms of the free plan.
const MAX_RADIUS = 225;
const MAX_SIDE = 450;
const TILES_A_PAGE = 3;
const MAX_BODY = 8192;
const GUIDE = "https://github.com/dimzachar/sidewalk-open-data/blob/master/docs/mcp.md";

const INSTRUCTIONS = `Street and sidewalk widths in Greek towns, from official sources, one record per street stretch. Read-only.
- When the question names a town, ask the other tools at once with its name. list_towns says which towns there are, and with a town the details of that one. A place outside them has no data here: for such a town or island each tool says that it is not on the map, and why. Pass that on.
- When the question names a place, such as a museum, station, harbour, town hall, school or neighbourhood, ask find_places with its name for the coordinates, and then streets_in_area around them. Do not guess coordinates. Where the nearest mapped street is 50 m or more from the place, say how far. What lies between is unknown.
- A state "none" means that a source recorded that there is no sidewalk. "unknown" means that no source says. Never report unknown as missing, or as zero.
- Many widths are classes: min_m 1 and max_m 2 is "between 1 and 2 m", and a null end is open. Give the range, not an exact figure.
- state "planned" is a plan, and kind "estimated" is an estimate. Neither is the street today.
- No source measures clear passage, so never say that a street is accessible or meets the 1.50 m rule. A sidewalk narrower than 1.5 m in total cannot meet it.
- part "sidewalk_at_obstacles" is the width left beside single obstacles. Under 1.5 m shows a problem, more proves nothing. 0 means that at one point an obstacle takes up the whole width of the sidewalk, or that it stops there. Never report the street as one without a sidewalk.
- marks is what a source recorded on a sidewalk beside its width: what is in the way, the guide path for blind people, its condition, its ramps, vehicles parked on it. Few towns have it. about_marks gives its date, source and limits: pass them on. A side without marks is unknown, never free.
- ramps_and_crossings has only what a source drew. Where it has none, that is unknown and not a missing ramp. A ramp never shows that a street is accessible.
- narrowest_streets ranks the streets of one town by one kind of width. Never merge its lists, and never compare places between towns: their classes differ.
- worst_streets and bad_streets_near_place count recorded widths of today only, never planned ones, and say the same as the pages they link to. Give their limits and links too. A street, place or town that they do not have is not known to be good.
- own_finding, in list_towns with a town, is what the municipality's own plan says about its sidewalks. Cite the municipality for it, with the plan, page, date, address and what it counts. It is not a figure of this dataset, may differ from it, and is no comparison between towns. Where a town has none, that says nothing about its plan.
- accessibility_plan, in list_towns, is how far the municipality's accessibility plan (Σχέδιο Αστικής Προσβασιμότητας) is by one source, with its address and the day it was seen. Say when that source is a news report. The plan may be further on since. nothing_found and unconfirmed are about the search: never say that a municipality has no plan, that a plan was not approved, or that it is late. approved does not mean that works were built.
- only_on_the_map, in the conditions of a town, names what the map of the site shows and these answers do not have, such as the condition of the sidewalks. Never say that nobody recorded it: send the person to the map.
- lies_in names the municipality of a stretch that is in the file of the town next door. Speak of that municipality for it, not of the town, and leave it out of the town's totals, as list_towns and narrowest_streets do. A stretch without lies_in is the town's, also along the boundary. The totals of streets_in_area are of the area, whichever municipality a street lies in.
- rebuilt_by is the month by which the sidewalks of a stretch were rebuilt, after its widths were recorded. Those widths are from before and may be wrong today: always say so, with rebuilt_source. rebuilt_part "not stated" means that the source names the street and not the part. worst_streets, narrowest_streets and bad_streets_near_place leave such stretches out. In streets_in_area they are "rebuilt since the recording", with metres of their own in the totals, and never among the missing, narrow or marked ones. A stretch without it may have been rebuilt too.
- for_the_council, in worst_streets and in list_towns with a town, links to the town's report, with a ready question for the municipal council and a letter with which a resident proposes it. Offer it when somebody asks what they can do about the sidewalks of a town.
- This server only reads. It cannot press "I can't pass here", write a report or send a letter. Give the link: the person changes the ready letter there and sends it.
- Left and right follow the direction in which the line is drawn. left_faces and right_faces give the compass side.
- Every answer has "conditions" with the credit and terms of each town in it. Pass them on. commercial_use "no" means non-commercial use only: say so. "covers" there says which streets the town's widths are of. A total or a share from an answer is only of those, never of the whole town: say so with the figure.
- Street names are in Greek. A street without a name on the map has where in its place, such as "Unnamed street between A and B": say that, and never give the street the name of one that it only meets.`;

const point = {
	lat: z.number().min(34).max(42).describe("Latitude of the middle, WGS 84"),
	lon: z.number().min(19).max(30).describe("Longitude of the middle, WGS 84"),
};
const paging = {
	offset: z.number().int().min(0).default(0).describe("next_offset of the answer before, to read on"),
	limit: z.number().int().min(1).max(100).default(30),
};
const radius = z.number().min(10).max(MAX_RADIUS).default(150).describe(`Metres, at most ${MAX_RADIUS}`);

const townName = z.string().max(40).describe("The town: its key from list_towns, or its whole name in English or Greek");
const language = z
	.enum(["en", "el"])
	.default("en")
	.describe("Language of the person who asks: el for Greek. The words of the site and the links come in it. The letter is always in Greek");

const places_language = language.describe("Language of the words in where: el for Greek, en with street names in Latin letters");

/** The kinds of scripts/ask_places.py, and the bus stops that only Agios Nikolaos has. */
const KINDS = [
	"school",
	"health",
	"bus_stop",
	"neighbourhood",
	"metro_station",
	"train_station",
	"harbour",
	"coach_station",
	"town_hall",
	"university",
	"museum",
	"stadium",
	"sight",
	"theatre",
	"beach",
	"park",
	"square",
	"former_train_station",
] as const;

const RECORDED = "recorded widths of today. Planned and estimated widths are never counted here";

const readOnly = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };
const answer = (body: object) => ({ content: [{ type: "text" as const, text: JSON.stringify(body) }] });
const refuse = (text: string) => ({ content: [{ type: "text" as const, text }], isError: true });

/** What whoever uses a town has to know and pass on. */
const conditions = (key: string, town: Town) => ({
	town: key,
	name: town.name.en,
	credit: town.credit,
	licence: town.licence ?? "none named",
	commercial_use: town.commercial_use,
	changes_allowed: town.changes_allowed,
	terms: town.terms.en,
	terms_url: town.terms_url,
	covers: town.coverage.en,
	...(town.only_on_the_map
		? {
				only_on_the_map: {
					not_in_these_answers: town.only_on_the_map.map(({ en }) => en),
					see: `The address of this server with /${key} in place of /mcp`,
				},
			}
		: null),
	...(town.commercial_use === "no" ? { important: `${town.name.en}: non-commercial use only, and the source must be named.` } : null),
});

const figures = ({ stretches, length_km, known_km, widths, marks }: Totals) => ({
	stretches,
	length_km,
	known_km,
	widths: widths.map(({ part, state, kind, stretches: n }) => `${state} ${part}, ${kind}: ${n} stretches`),
	...(marks ? { marks } : null),
});

/** All that list_towns says of one town. Its totals are of the streets that lie in its municipality. */
const detailed = (key: string, town: Town) => ({
	...conditions(key, town),
	bounds: town.bounds,
	...figures(town.without_next_municipality ?? town),
	...(town.next_municipality
		? {
				in_the_next_municipality: {
					note: "These stretches are in the town's file and lie in another municipality. The totals here leave them out, as the site does. ramps_and_crossings counts the whole file.",
					where: town.next_municipality,
				},
			}
		: null),
	...(town.features ? { ramps_and_crossings: town.features } : null),
	...(town.own_finding ? { own_finding: town.own_finding } : null),
	accessibility_plan: town.accessibility_plan,
});
const partsOf = (widths: Town["widths"]) => [...new Set(widths.map(({ part }) => part))];

const MARKS =
	"in_the_way lists what hinders a wheelchair or a person walking. No width left there is recorded. In Orestiada it is only street_furniture, where the survey says that it gets in the way. " +
	'extent "side": at one point or more of that side of the block, and nobody recorded where. "none" means that every kind was looked for and none was marked. ' +
	'extent "place" or "length": places has [kind, metre] or [kind, from, to], in metres along the line of the stretch from its first point, which line_starts gives where the line itself is not shown. ' +
	"guide_path is the special tiles for blind people along the whole side, a part of it, or none; the word present (Orestiada) means that they are there, and the source does not say along how much. ramps (Orestiada) is what the survey says of the ramps of a whole sidewalk: none, not_to_standard, present (standard not stated) or to_standard, without where they are. Every stretch along that sidewalk repeats the words of Orestiada, so count metres, not stretches as sidewalks. condition is the source's own rating, in its own words, so do not compare towns or add them up. Words that end in by_damage_and_obstacles rate damaged slabs and obstacles together, and the plan does not say which it found. Words that start with paving_ rate the paving alone. Words that end in _quality are from the plans of Chaidari and Pyli, which do not explain what they rate. few_or_no_obstacles does not mean that the way is clear. Sides called narrower and wider are the two sidewalks of a street whose source does not say which is on which side. A date of null means that the source gives none. " +
	"parked_on_sidewalk is how many vehicles stood illegally on the sidewalk of a whole side of a block when the source counted them, not how many stand there now. Every stretch along that side repeats the count with the same count_id: never add it up twice. counted_here has the sum for the stretches shown, each count once.";

/** The vehicles on the sidewalks of these stretches, each count once. */
function vehicles(stretches: Array<Stretch>) {
	const counts = new Map(
		stretches.flatMap(({ marks }) =>
			Object.values(marks ?? {}).flatMap(({ parked_on_sidewalk: at }) => (at ? [[at.count_id, at.vehicles] as const] : [])),
		),
	);
	return counts.size
		? { counted_here: { vehicles_on_the_sidewalk: [...counts.values()].reduce((sum, n) => sum + n, 0), sides_of_blocks: counts.size } }
		: null;
}

/** What a reader has to know about the marks of some stretches, for each town that has any here. */
function aboutMarks(stretches: Array<Stretch>, towns: Record<string, Town>) {
	const marked = [...new Set(stretches.flatMap(({ marks, town }) => (marks ? [town] : [])))];
	return marked.length
		? {
				about_marks: {
					how_to_read: MARKS,
					towns: marked.map((town) => ({
						town,
						recorded: (towns[town].marks ?? []).map(({ subject, extents, date, source }) => ({ subject, extents, date, source })),
						...vehicles(stretches.filter((stretch) => stretch.town === town)),
					})),
				},
			}
		: null;
}

/** The conditions of every town in an answer, and where its figures come from. marked: the stretches shown, when their marks are shown too. */
async function origin(stretches: Array<Pick<Stretch, "town">>, widths: Array<Pick<Width, "source">>, marked: Array<Stretch> = []) {
	const { towns, sources } = await readIndex();
	const about = aboutMarks(marked, towns);
	const used = [...widths, ...(about?.about_marks.towns.flatMap(({ recorded }) => recorded) ?? [])];
	return {
		...about,
		conditions: [...new Set(stretches.map(({ town }) => town))].map((key) => conditions(key, towns[key])),
		sources: Object.fromEntries(
			[...new Set(used.map(({ source }) => source))].map((id) => {
				const { title, url, published, method } = sources[id];
				return [id, { title, url, published, method: method.en }];
			}),
		),
	};
}

type Sidewalks =
	| "rebuilt since the recording"
	| "none on both sides"
	| "none on one side"
	| "on both sides"
	| "not fully known"
	| "pedestrian street"
	| "steps";
function sidewalks({ on_foot, sidewalk_left: left, sidewalk_right: right, rebuilt_by }: Stretch): Sidewalks {
	if (on_foot || left === "not applicable" || right === "not applicable") {
		return on_foot === "steps" ? "steps" : "pedestrian street";
	}
	if (rebuilt_by !== undefined) {
		return "rebuilt since the recording"; // its widths are from before the works
	}
	if (left === "none" && right === "none") {
		return "none on both sides";
	}
	if (left === "none" || right === "none") {
		return "none on one side"; // the other side can be unknown
	}
	return left === "known" && right === "known" ? "on both sides" : "not fully known";
}

const certainlyUnder = (stretch: Stretch, metres: number) =>
	stretch.rebuilt_by === undefined &&
	today(stretch, "sidewalk").some(
		({ min_m, max_m }) => typeof max_m === "number" && (max_m < metres || (max_m === metres && min_m !== max_m)),
	);

/** Words of a source that name nothing in the way. */
const NOTHING = new Set(["none", "few_or_no_obstacles", "none_counted_per_100m"]);
/** The low steps of each source. Their scales differ, so the word itself is always in the answer. */
const POOR = new Set([
	"poor",
	"worn",
	"poor_by_damage_and_obstacles",
	"very_low_by_damage_and_obstacles",
	"low_by_damage_and_obstacles",
	"paving_poor",
	"very_low_quality",
	"low_quality",
	"poor_quality",
]);
const ON_A_SIDE = {
	"something in the way": ({ in_the_way }: Marks) => in_the_way?.some((word) => !NOTHING.has(word)) ?? false,
	"guide path": ({ guide_path }: Marks) => guide_path === "whole" || guide_path === "part" || guide_path === "present",
	"poor condition": ({ condition }: Marks) => condition !== undefined && POOR.has(condition),
	"vehicles on the sidewalk": ({ parked_on_sidewalk }: Marks) => parked_on_sidewalk !== undefined,
};
type Marked = keyof typeof ON_A_SIDE;
/** What a source must have looked for, before an empty answer says anything. */
const SUBJECT = {
	"something in the way": "in_the_way",
	"guide path": "guide_path",
	"poor condition": "condition",
	"vehicles on the sidewalk": "parked_on_sidewalk",
} as const;
const looked = ({ marks }: Stretch, subject: keyof Marks) => Object.values(marks ?? {}).some((on) => on[subject] !== undefined);
const hasMark = ({ marks }: Stretch, wanted: Marked) => Object.values(marks ?? {}).some(ON_A_SIDE[wanted]);

const FEATURES =
	"No source has all of them, so what is not here is unknown. A field that is left out was not recorded. A ramp does not show that a street is accessible. " +
	"ramps says whether a crossing has a ramp at both ends, one end or neither. setting level_or_pedestrian_street means that the crossing is level or at a pedestrian street, where the survey asks for no ramp. " +
	"In Chania this is worked out from the ramps that the same survey drew within 6 m of an end, adequate or not. condition (Athens) and rating (Chania) are the sources' own judgement. For OpenStreetMap the date is the last edit.";

/** Recorded as lacking. A blank is unknown, and a level crossing needs no ramp. */
const lacks = ({ setting, ramps, condition, rating }: Feature) =>
	(setting !== "level_or_pedestrian_street" && (ramps === "none" || ramps === "one_end")) ||
	condition === "poor" ||
	rating === "not_adequate";

/** How many of each kind, and what is recorded of them. */
function totals(features: Array<Feature>) {
	const sum: Record<string, Record<string, number>> = {};
	for (const { feature, setting, ramps, condition, rating } of features) {
		const level = setting === "level_or_pedestrian_street" ? "level or at a pedestrian street" : undefined;
		const says =
			feature === "crossing"
				? (level ?? (ramps ? `ramps: ${ramps}` : "ramps not recorded"))
				: feature === "ramp"
					? (condition ?? rating ?? "condition not recorded")
					: "drawn";
		sum[feature] ??= {};
		sum[feature][says] = (sum[feature][says] ?? 0) + 1;
	}
	return sum;
}

/** What is blank is left out, except an open end of a range. */
const filled = (record: object) =>
	Object.fromEntries(Object.entries(record).filter(([key, value]) => value !== null || key === "min_m" || key === "max_m"));

/** A stretch as a reader needs it: where it is and what is recorded, without its line. */
function told(stretch: Stretch) {
	const { line, widths, ...rest } = stretch;
	const [lon, lat] = middle(line);
	const exact = Object.values(stretch.marks ?? {}).some(({ places }) => places);
	return {
		...filled(rest),
		sidewalks: sidewalks(stretch),
		middle: { lat, lon },
		...(exact ? { line_starts: { lat: line[0][1], lon: line[0][0] } } : null),
		widths: widths.map(filled),
	};
}

function lengths(stretches: Array<Stretch>) {
	const sum: Partial<Record<Sidewalks, number>> = {};
	for (const stretch of stretches) {
		const kind = sidewalks(stretch);
		sum[kind] = Math.round((sum[kind] ?? 0) + stretch.length_m);
	}
	return sum;
}

const page = (total: number, offset: number, shown: number) => ({
	total,
	shown,
	...(offset + shown < total ? { next_offset: offset + shown } : null),
});

/** Names are Greek with accents. People leave those out, and capitals have none. */
const plain = (text: string) => text.normalize("NFD").replaceAll(/\p{M}/gu, "").toLowerCase().replaceAll("ς", "σ").trim();

const called = ({ state, part, kind }: Pick<Ranking, "part" | "state" | "kind">) => `${state} ${part}, ${kind}`;
/** People say Χανιά or Chania. Only a whole name counts, because Irakleio in Attica is not Heraklion. */
function keyOf(town: string, towns: Record<string, Town>): string | undefined {
	const wanted = plain(town);
	return Object.keys(towns).find((key) => key === wanted || plain(towns[key].name.en) === wanted || plain(towns[key].name.el) === wanted);
}
/** What is said of places that are not on the map, by their numbers in the file of names. The one that is spelt as it was typed goes first. */
async function goneTold(at: Array<number>, asked: string) {
	const { places, of } = await readTownNames();
	const { site } = await readAskIndex();
	const rank = ([en, el]: [string, string, ...Array<string>]) => {
		const typed = asked.trim();
		return [en, el].some((name) => name.toLowerCase() === typed.toLowerCase())
			? 0
			: [en, el].some((name) => plain(name) === plain(typed))
				? 1
				: 2;
	};
	// a town stands before its municipality of the same name, and one of the two is enough
	const one_each = at.filter((i, n) => at.findIndex((other) => places[other][2] === places[i][2]) === n);
	return one_each
		.toSorted((a, b) => rank(places[a]) - rank(places[b]))
		.map((i) => {
			const [en, el, id] = places[i];
			const [name, why, page_id, town] = of[id];
			return {
				name: en,
				name_el: el,
				municipality: { en: name[0], el: name[1] },
				why: { en: why[0], el: why[1] },
				...(town ? { town_of_the_same_municipality_with_data: town } : { page: `${site}/coverage#${encodeURIComponent(page_id)}` }),
			};
		});
}
const firstOf = <T>(asked: string, by: Record<string, Array<T> | undefined>): Array<T> =>
	keysOf(asked)
		.map((key) => by[key])
		.find((some) => some !== undefined) ?? [];
/** The towns and islands with that name that are not on the map, and why. */
const notOnTheMap = async (asked: string) => goneTold(firstOf(asked, (await readTownNames()).missing), asked);
/** Those that sound like a town with data and are spelt another way, as Πυλί on Kos beside Πύλη. ahead: that is how the name was typed, and not as the town. */
async function besideATown(asked: string, towns: Record<string, Town>) {
	const { beside, places } = await readTownNames();
	const at = firstOf(asked, beside);
	const typed = plain(asked.trim());
	return {
		gone: at.length ? await goneTold(at, asked) : [],
		ahead: keyOf(asked, towns) === undefined && at.some((i) => plain(places[i][1]) === typed || plain(places[i][0]) === typed),
	};
}
/** The towns whose name is nearest to one that nothing has. */
async function townsLike(asked: string, towns: Record<string, Town>) {
	const titles = Object.entries(towns).map(([key, { name }]): [string, Array<string>] => [key, [name.en, name.el]]);
	const near = nearestTowns(await readTownNames(), titles, asked);
	return {
		...(near.towns.length
			? { towns_with_data: near.towns.map((town) => ({ town, name: towns[town].name.en, name_el: towns[town].name.el })) }
			: null),
		...(near.missing.length ? { towns_not_on_the_map: await goneTold(near.missing, asked) } : null),
	};
}
/** What stands before the regions behind a name, and the towns with data that lie in them: "Ηράκλειο Κρήτης" is Ηράκλειο in Crete. */
async function beforeRegion(asked: string) {
	const { regions } = await readTownNames();
	const words = asked.split(/[\s,()]+/).filter(Boolean);
	let inside: Array<string> | undefined;
	while (words.length > 1) {
		const heard = spellings(words.at(-1) ?? "");
		const those = regions.filter(([own]) => own.split(" ").some((word) => heard.includes(word))).flatMap(([, towns]) => towns);
		if (!those.length) {
			break;
		}
		const before = inside;
		inside = before ? before.filter((town) => those.includes(town)) : those;
		words.pop();
	}
	return inside && { name: words.join(" "), inside };
}
const NOT_HERE =
	"This place is not on the map, so there is no data of its streets here. Say so, and why. That is not a finding about them. Do not answer with a street of the same name in another town.";
/** A town by any of its names, or what is known instead: the towns that it can mean, why it is not on the map, or the nearest names. */
export async function lookUpTown(
	asked: string,
	towns: Record<string, Town>,
): Promise<{ town: string } | { several: Array<string> } | { told: object } | { unknown: true }> {
	const key = keyOf(asked, towns);
	if (key !== undefined) {
		return { town: key };
	}
	const named_so = firstOf(asked, (await readTownNames()).known);
	const beside = await besideATown(asked, towns);
	if (beside.ahead) {
		return {
			told: { on_the_map: false, note: NOT_HERE, not_on_the_map: beside.gone, a_town_with_data_that_sounds_the_same: named_so },
		};
	}
	if (named_so.length === 1) {
		return { town: named_so[0] };
	}
	if (named_so.length) {
		return { several: named_so };
	}
	const gone = await notOnTheMap(asked);
	if (gone.length) {
		return { told: { on_the_map: false, note: NOT_HERE, not_on_the_map: gone } };
	}
	const region = await beforeRegion(asked);
	if (region) {
		const there = firstOf(region.name, (await readTownNames()).known).filter((town) => region.inside.includes(town));
		if (there.length === 1) {
			return { town: there[0] };
		}
		const missing = there.length ? [] : await notOnTheMap(region.name);
		if (missing.length) {
			return { told: { on_the_map: false, note: NOT_HERE, not_on_the_map: missing } };
		}
	}
	const like = await townsLike(asked, towns);
	return Object.keys(like).length
		? {
				told: {
					note: `There is no town "${asked}". These names are the nearest. Do not take one for the answer: ask the person whether it is meant.`,
					did_you_mean: like,
				},
			}
		: { unknown: true };
}
/** The same for a tool: the town, or the answer that says why there is none. */
async function townOf(
	asked: string,
	towns: Record<string, Town>,
): Promise<{ town: string; none?: undefined } | { town?: undefined; none: ReturnType<typeof answer> }> {
	const found = await lookUpTown(asked, towns);
	if ("town" in found) {
		return found;
	}
	if ("told" in found) {
		return { none: answer(found.told) };
	}
	return {
		none: refuse(
			"several" in found
				? `"${asked}" can mean several towns here: ${found.several.join(", ")}. Ask again with one of them.`
				: `There is no town "${asked}". If it is a neighbourhood, station, sight or other place, find_places finds it by name. Known towns: ${Object.keys(towns).join(", ")}.`,
		),
	};
}

/** The missing town that stands beside other words, as in "λιμάνι Αίγινας". */
async function townIn(name: string) {
	const words = name.split(/\s+/);
	for (const some of [name, words.slice(1).join(" "), words.slice(0, -1).join(" "), ...words.toReversed()]) {
		for (const one of [some, some.replace(/[sς]$/, "")]) {
			const gone = one.length > 3 ? await notOnTheMap(one) : [];
			if (gone.length) {
				return gone;
			}
		}
	}
	return [];
}

/** The town that has just the name of a place that was asked for, as Πλάκα is a neighbourhood of Athens and a village elsewhere. */
async function alsoATown(name: string, all: Record<string, Town>) {
	const { known } = await readTownNames();
	const towns = [...new Set(keysOf(name).flatMap((key) => known[key] ?? []))];
	const { gone, ahead } = towns.length ? await besideATown(name, all) : { gone: await notOnTheMap(name), ahead: false };
	const [here, away] = [
		towns.length ? { also_a_town_with_data: towns } : null,
		gone.length ? { also_a_town_that_is_not_on_the_map: gone } : null,
	];
	return ahead ? { ...away, ...here } : { ...here, ...away };
}

const six = (n: number) => Math.round(n * 1e6) / 1e6;
const FAR = 3000; // metres: no mapped street further away is looked for
/** Where the nearest mapped street is, for a point that has none around it. */
async function nearestTo(lat: number, lon: number, towns: Record<string, Town>) {
	const here = scale(lat);
	const [first] = (await readNearest(lat, lon, FAR))
		.map((stretch) => {
			const at = nearest(flat(stretch.line, { lat, lon }));
			return { stretch, at, away: Math.hypot(...at) };
		})
		.toSorted((a, b) => a.away - b.away);
	if (first && first.away <= FAR) {
		const {
			stretch: { town, street_name },
			at: [x, z],
			away,
		} = first;
		return {
			nearest_mapped_street: {
				distance_m: Math.round(away),
				town,
				...(street_name ? { street_name } : null),
				lat: six(lat - z / here.lat),
				lon: six(lon + x / here.lon),
				note: "In a straight line. Ask around this point if that helps, and say how far it is from the place that the person asked about.",
			},
		};
	}
	const [[key, km]] = Object.entries(towns)
		.map(([name, { bounds }]): [string, number] => {
			const [[south, west], [north, east]] = bounds;
			return [name, Math.hypot(Math.max(south - lat, lat - north, 0) * here.lat, Math.max(west - lon, lon - east, 0) * here.lon) / 1000];
		})
		.toSorted((a, b) => a[1] - b[1]);
	return {
		nearest_mapped_street: {
			further_than_m: FAR,
			nearest_town_with_data: key,
			...(km >= 1 ? { about_km: Math.round(km) } : null),
			note: "The kilometres are to the edge of that town's area, in a straight line. It does not stand in for the place that the person asked about.",
		},
	};
}

/** Names whose terms keep them apart from the widths are only joined in the answer. */
async function namesOf(town: string, lacking: Set<string>) {
	const names = new Map<string, string>();
	if (lacking.size) {
		for (const [name, { ids }] of Object.entries(await readStreets(town))) {
			for (const id of ids) {
				if (lacking.has(id)) {
					names.set(id, name);
				}
			}
		}
	}
	return names;
}
async function named(town: string, streets: Ranking["streets"]) {
	const names = await namesOf(town, new Set(streets.filter(({ street_name }) => street_name === null).map(({ id }) => id)));
	return streets.map((street) => ({ ...street, street_name: street.street_name ?? names.get(street.id) ?? null }));
}

/** For each stretch without a name in the data: where it is, in the words of the pages, or the name that is kept apart. By town, because ids are of a town. */
async function placed(lacking: Array<{ town: string; id: string }>, lang: Language) {
	const found = new Map<string, { street_name: string } | { where: string }>();
	for (const town of new Set(lacking.map((one) => one.town))) {
		const ids = lacking.flatMap((one) => (one.town === town ? [one.id] : []));
		const where = await readUnnamed(town, lang);
		const apart = await namesOf(town, new Set(ids.filter((id) => where(id) === undefined)));
		for (const id of ids) {
			const [words, street_name] = [where(id), apart.get(id)];
			if (words !== undefined) {
				found.set(id, { where: words });
			} else if (street_name !== undefined) {
				found.set(id, { street_name });
			}
		}
	}
	return found;
}
const nameless = (stretches: Array<Stretch>) => stretches.filter(({ street_name }) => !street_name);

/** Names to choose from, as they stand on the map and in Latin letters. */
const listed = (streets: Array<Street>) => ({
	names: streets.map(({ name }) => name),
	names_in_latin_letters: streets.map(({ latin }) => latin),
	...(streets.some(({ second }) => second)
		? { also_called: Object.fromEntries(streets.flatMap(({ name, second }) => (second ? [[name, second]] : []))) }
		: null),
});

/** Where the texts are that a resident or a councillor can take to the council of a town. */
async function forTheCouncil(town: string) {
	const { site, question } = await readAskIndex();
	const districts = question[town];
	if (districts === undefined) {
		return null;
	}
	return {
		for_the_council: {
			report: `${site}/${town}?report`,
			report_in_greek: `${site}/${town}?report&lang=el`,
			has: "The town's report to print for a council meeting, a question about its sidewalks that a councillor can hand in to the municipal council, and a letter with which a resident proposes that question to the council. The texts are in Greek and ready to copy, with a translation on the English page.",
			...(districts
				? {
						districts: `The link opens district 1 of ${districts}. Each district has a proposal for its own council in place of the question: the person chooses the district there. The question for the municipal council is in the report for all of the city, which has a button of its own there.`,
					}
				: null),
			note: "What the question asks depends on what is known of the town, so read it before saying what is in it. Nothing is sent from there or from here, and a council does not have to discuss a resident's proposal.",
		},
	};
}

/** What to say of a town that a list leaves out. */
function without({ widths }: Town) {
	const plans = widths.some(({ state }) => state === "planned");
	const today_has = widths.some(({ part, state, kind }) => part === "sidewalk" && state === "existing" && kind !== "estimated");
	return today_has
		? { instead: "narrowest_streets and streets_in_area have the sidewalk widths that are recorded for this town." }
		: {
				important: `No source here records the sidewalks of this town as they are today.${plans ? " Planned widths do not say what is there." : ""}`,
			};
}

interface Area {
	lat: number;
	lon: number;
	radius_m: number;
	sidewalk: "any" | "missing" | "missing on both sides" | "not fully known";
	narrower_than_m?: number;
	marked?: Marked;
	language: Language;
	offset: number;
	limit: number;
}
/** The stretches around a point as they are told, and the same ones as the dataset has them. Also for worker/api.ts. */
export async function streetsInArea({ lat, lon, radius_m, sidewalk, narrower_than_m, marked, language: lang, offset, limit }: Area) {
	const [{ towns }, there] = await Promise.all([readIndex(), readBox(boxAround(lat, lon, radius_m))]);
	const near = there
		.map((stretch) => ({ stretch, away: distance(flat(stretch.line, { lat, lon })) }))
		.filter(({ away }) => away <= radius_m)
		.toSorted((a, b) => a.away - b.away || (a.stretch.id < b.stretch.id ? -1 : 1));
	const wanted = near.filter(({ stretch }) => {
		const kind = sidewalks(stretch);
		return (
			(sidewalk === "any" ||
				(sidewalk === "missing" && kind.startsWith("none on")) ||
				(sidewalk === "missing on both sides" && kind === "none on both sides") ||
				kind === sidewalk) &&
			(narrower_than_m === undefined || certainlyUnder(stretch, narrower_than_m)) &&
			(marked === undefined || (stretch.rebuilt_by === undefined && hasMark(stretch, marked)))
		);
	});
	const shown = wanted.slice(offset, offset + limit);
	const all = near.map(({ stretch }) => stretch);
	const some = shown.map(({ stretch }) => stretch);
	const where = await placed(nameless(some), lang);
	const about = {
		...(await origin(
			all,
			some.flatMap(({ widths }) => widths),
			some,
		)),
		...(all.length
			? null
			: {
					note: "No street in the dataset here. That is not a finding about the streets: see list_towns for the places covered.",
					...(await nearestTo(lat, lon, towns)),
				}),
		...(marked !== undefined && all.length && !all.some((stretch) => looked(stretch, SUBJECT[marked]))
			? {
					important: `No source here records "${marked}" for these streets. That does not mean that there is none.${all.some(({ town }) => towns[town].only_on_the_map) ? " only_on_the_map in conditions says what the map has beyond these answers." : ""}`,
				}
			: null),
		metres_of_street_in_the_area: lengths(all),
		...page(wanted.length, offset, shown.length),
		stretches: shown.map(({ stretch, away }) => ({ ...told(stretch), ...where.get(stretch.id), distance_m: Math.round(away) })),
	};
	return { told: about, some };
}

/** One list of a town's streets, narrowest first. Also for worker/api.ts. */
export async function narrowestStreets(
	town: string,
	{ part, kind, offset, limit }: Pick<Ranking, "part"> & { kind?: Width["kind"]; offset: number; limit: number },
) {
	const { least_read_m, lists } = await readRankings(town);
	// the file has the survey first, which covers most streets. A plan never stands in for today
	const list = lists.find((one) => one.part === part && (kind ? one.kind === kind : one.state === "existing"));
	const others = lists.filter((one) => one !== list).map(called);
	if (!list) {
		return {
			note: `No ${kind ?? "present-day"} ${part} widths to rank in ${town}. That is not a finding about its streets.`,
			lists_there_are: others,
		};
	}
	const { streets, streets_ranked, streets_only_missing, classes, sources } = list;
	const shown = await named(town, streets.slice(offset, offset + limit));
	return {
		...(await origin(
			[{ town }],
			sources.map((source) => ({ source })),
		)),
		list: called(list),
		...(list.state === "planned" ? { important: "These are planned widths, not the streets of today." } : null),
		other_lists: others,
		left_out: `Streets without a name, with under ${least_read_m} m read, pedestrian streets and steps, estimates and figures of low confidence. Streets with the same name count as one.`,
		streets_ranked,
		...(part === "sidewalk" ? { streets_not_ranked_because_every_sidewalk_read_is_missing: streets_only_missing } : null),
		...(classes.length ? { streets_by_typical_class: classes } : null),
		...page(streets.length, offset, shown.length),
		...(streets.length < streets_ranked ? { note: `Only the first ${streets.length} can be listed.` } : null),
		streets: shown,
	};
}

function buildServer(): McpServer {
	const server = new McpServer(
		{ name: "greek-sidewalk-widths", title: "Greek street and sidewalk widths", version: "1.0.0", websiteUrl: GUIDE },
		{ instructions: INSTRUCTIONS },
	);

	server.registerTool(
		"list_towns",
		{
			title: "Towns with data",
			description:
				"Which Greek towns have data, and whether it is of today or a plan. Short, for all towns. " +
				"With a town, it gives the details of that one: the length known, each kind of width, the area covered, the credit and the terms, and what the municipality's own plan says about its sidewalks, with its page, and how far its accessibility plan (ΣΑΠ) is. The other tools take the name of a town at once.",
			inputSchema: z.object({
				town: townName.optional(),
				details: z.boolean().default(false).describe("The details of every town in one answer, about 80,000 characters. For programs"),
			}),
			annotations: readOnly,
		},
		async ({ town: asked, details }) => {
			const { towns } = await readIndex();
			const whole_dataset = "The address of this server with /data in place of /mcp";
			if (asked !== undefined) {
				const { town: key, none } = await townOf(asked, towns);
				if (key === undefined) {
					return none;
				}
				const { gone } = await besideATown(asked, towns);
				return answer({
					whole_dataset,
					towns: [detailed(key, towns[key])],
					...(await forTheCouncil(key)),
					...(gone.length ? { sounds_the_same_and_is_not_on_the_map: gone } : null),
				});
			}
			const all = Object.entries(towns);
			if (details) {
				return answer({ whole_dataset, towns: all.map(([key, town]) => detailed(key, town)) });
			}
			return answer({
				whole_dataset,
				note:
					"today and planned name the parts of the street with widths on record, marks what else is recorded of its sidewalks, drawn what ramps_and_crossings has, and own_finding that the municipality's own plan says something about its sidewalks. accessibility_plan is how far that plan is by the source found: nothing_found does not mean that there is none. A town without sidewalk under today has no record of its sidewalks as they are. " +
					"Ask again with town for its details, terms and credit, which every other tool gives too, or with details true for those of all towns.",
				towns: all.map(([key, { name, commercial_use, widths, marks, features, own_finding, accessibility_plan }]) => ({
					town: key,
					name: name.en,
					name_el: name.el,
					commercial_use,
					today: partsOf(widths.filter(({ state, kind }) => state === "existing" && kind !== "estimated")),
					planned: partsOf(widths.filter(({ state }) => state === "planned")),
					...(marks ? { marks: marks.map(({ subject }) => subject) } : null),
					...(features ? { drawn: features.map(({ feature }) => feature) } : null),
					...(own_finding ? { own_finding: true } : null),
					accessibility_plan: accessibility_plan.state,
				})),
			});
		},
	);

	server.registerTool(
		"streets_in_area",
		{
			title: "Streets around a point",
			description:
				"Road and sidewalk widths of the street stretches within a radius of a point, nearest first, with the total length by kind of sidewalk. " +
				"In Athens, Chania, Orestiada, Rafina, Florina and Kos also what is in the way on each sidewalk, in Athens, Orestiada and Corinth the guide path for blind people, in Athens, Irakleio (Attica), Orestiada and the towns whose plan rates it (marks in list_towns) the condition, in Orestiada whether the sidewalk has ramps, and in Chania the vehicles parked illegally on the sidewalk in 2019. " +
				"Use it for questions such as which streets near a school have no sidewalk. The totals count the whole area, not only this page.",
			inputSchema: z.object({
				...point,
				radius_m: radius,
				sidewalk: z
					.enum(["any", "missing", "missing on both sides", "not fully known"])
					.default("any")
					.describe('Which stretches to list. "missing" is a recorded absence on at least one side'),
				narrower_than_m: z
					.number()
					.positive()
					.max(10)
					.optional()
					.describe("Only stretches with a sidewalk that is certainly narrower, or absent"),
				marked: z
					.enum(["something in the way", "guide path", "poor condition", "vehicles on the sidewalk"])
					.optional()
					.describe(
						'Only stretches where a source marks this on at least one side. "poor condition" is what a source rates low in its own words, such as poor (Athens, Orestiada), worn (Irakleio in Attica) low_quality (Chaidari) or poor_quality (Pyli). Vehicles were counted in Chania only, in 2019. Few towns have marks: see list_towns',
					),
				language: places_language,
				...paging,
			}),
			annotations: readOnly,
		},
		async (asked) => answer((await streetsInArea(asked)).told),
	);

	server.registerTool(
		"ramps_and_crossings",
		{
			title: "Ramps, crossings and steps around a point",
			description:
				"Places to cross, kerb ramps, steps, kerbs and pieces of guide path for blind people within a radius of a point, nearest first, each with its street, date and source, and totals for the whole area. " +
				"Use it for questions such as which crossings near a school have no ramp. " +
				"Only Athens (crossings and ramps, 2022), Chania (crossings and ramps along the main streets, 2019), Corinth (ramps and guide paths of its main streets, May 2024, without their condition), Agios Nikolaos and Elounda (mostly OpenStreetMap) have any.",
			inputSchema: z.object({
				...point,
				radius_m: radius,
				feature: z.enum(["crossing", "ramp", "steps", "kerb", "guide_path"]).optional().describe("Only this kind"),
				lacking: z
					.boolean()
					.default(false)
					.describe(
						"Only crossings that the source records without a ramp at one end or both, and ramps in poor condition or rated not adequate",
					),
				language: places_language,
				...paging,
			}),
			annotations: readOnly,
		},
		async ({ lat, lon, radius_m, feature, lacking: only_lacking, language: lang, offset, limit }) => {
			const [{ towns }, there] = await Promise.all([readIndex(), readFeatures(boxAround(lat, lon, radius_m))]);
			const near = there
				.map((one) => ({ one, away: distance(flat([[one.lon, one.lat]], { lat, lon })) }))
				.filter(({ away }) => away <= radius_m)
				.toSorted((a, b) => a.away - b.away || (a.one.feature_id < b.one.feature_id ? -1 : 1));
			const wanted = near.filter(({ one }) => (feature === undefined || one.feature === feature) && (!only_lacking || lacks(one)));
			const shown = wanted.slice(offset, offset + limit);
			const all = near.map(({ one }) => one);
			const beside = shown.flatMap(({ one: { town, streets, stretch_ids } }) =>
				streets?.length ? [] : stretch_ids.map((id) => ({ town, id })),
			);
			const where = await placed(beside, lang);
			const besideOf = ({ streets, stretch_ids }: Feature) =>
				streets?.length ? undefined : stretch_ids.map((id) => where.get(id)).find((words) => words !== undefined);
			return answer({
				how_to_read: FEATURES,
				...(await origin(all, all)),
				...(all.length
					? null
					: {
							note: "Nothing is drawn here. That is unknown, and does not mean that there is no ramp, crossing or step.",
							towns_with_any: Object.keys(towns).filter((key) => towns[key].features),
						}),
				in_the_area: totals(all),
				...page(wanted.length, offset, shown.length),
				features: shown.map(({ one, away }) => ({ ...one, ...besideOf(one), distance_m: Math.round(away) })),
			});
		},
	);

	server.registerTool(
		"find_street",
		{
			title: "A street by name",
			description:
				"Widths along one street, by its name in Greek or in Latin letters, also with its neighbourhood behind it, in Athens, Chania, Orestiada, Rafina, Florina and Kos what is in the way on its sidewalks, in Athens, Irakleio (Attica), Orestiada and the towns whose plan rates it (marks in list_towns) their condition, in Athens, Orestiada and Corinth the guide path for blind people, in Orestiada whether the sidewalk has ramps, and in Chania the vehicles parked illegally on them in 2019. Accents and capitals do not matter, and a first name may be left out or cut short. If several names fit, it lists them so that you can choose. For a name with a slip it offers the nearest names. Long streets come in parts.",
			inputSchema: z.object({
				town: townName,
				name: z.string().min(2).max(80).describe("Name of the street, for example Αβέρωφ, Averof or Ελ. Βενιζέλου"),
				part: z.number().int().min(1).default(1).describe("next_part of the answer before, to read on"),
			}),
			annotations: readOnly,
		},
		async ({ town: asked, name, part }) => {
			const { towns } = await readIndex();
			const { town, none } = await townOf(asked, towns);
			if (town === undefined) {
				return none;
			}
			const [streets, by_name] = await Promise.all([readStreets(town), readStreetNames(town)]);
			const { found: fitting, number, area } = streetsCalled(by_name, name);
			const whole = fitting.filter(({ full }) => full);
			const just = (one: string) => plain(one) === plain(name);
			const same_letters = whole.filter(({ latin }) => just(latin));
			const exact =
				whole.find((street) => street.name === name) ??
				whole.find((street) => just(street.name)) ??
				(same_letters.length === 1 ? same_letters[0] : undefined);
			const one = exact ?? (whole.length === 1 ? whole[0] : fitting.length === 1 ? fitting[0] : undefined);
			const left_out = {
				...(number === undefined ? null : { left_out: `The house number ${number}: the map has none.` }),
				...(area === undefined
					? null
					: {
							neighbourhood:
								"Left out: this is the whole street in the town, and not only its part in the neighbourhood that was asked for.",
						}),
			};
			if (!one) {
				if (fitting.length) {
					return answer({
						note: "Several streets fit. Ask again with one of these names, or ask the person which one is meant. Those that fit best and are longest come first.",
						...left_out,
						...listed(fitting.slice(0, 40)),
						names_found: fitting.length,
					});
				}
				const near = nearestNames(by_name, name);
				return near.length
					? answer({
							note: `No street in ${town} is called "${name}". These names are the nearest. Do not take one for the answer: ask the person whether it is meant.`,
							did_you_mean: listed(near),
						})
					: refuse(
							`No street in ${town} has "${name}" in its name. Some stretches have no name: streets_in_area finds those. A station, sight, neighbourhood or other place is found by find_places.`,
						);
			}
			const chosen = one.name;
			const others = fitting.filter((street) => street !== one);
			const { tiles, ids } = streets[chosen];
			const from = (part - 1) * TILES_A_PAGE;
			const here = tiles.slice(from, from + TILES_A_PAGE);
			const own = new Set(ids);
			// a stretch lies in every tile that it touches: count it in the one where it begins
			const found = (await readTiles(here)).filter(({ id, line }) => own.has(id) && here.includes(tileOf(line[0])));
			const stretches = [...new Map(found.map((stretch) => [stretch.id, stretch])).values()];
			return answer({
				...(await origin(
					stretches,
					stretches.flatMap(({ widths }) => widths),
					stretches,
				)),
				street: chosen,
				name_in_latin_letters: one.latin,
				...(one.second ? { also_called: one.second } : null),
				...left_out,
				...(others.length
					? {
							other_streets_that_fit: {
								note: "If the person may mean one of these, say which one this answer is about.",
								...listed(others.slice(0, 10)),
								found: others.length,
							},
						}
					: null),
				stretches_in_all: ids.length,
				parts: Math.ceil(tiles.length / TILES_A_PAGE),
				...(from + TILES_A_PAGE < tiles.length ? { next_part: part + 1 } : null),
				metres_in_this_part: lengths(stretches),
				stretches: stretches.map(told),
			});
		},
	);

	server.registerTool(
		"narrowest_streets",
		{
			title: "The narrowest streets of a town",
			description:
				"Streets of one town, narrowest first, by the width of the sidewalk, the road or the whole street. One list comes from one kind of source, and planned widths only come when you ask for that kind. " +
				"A street stands where its typical width puts it: half of the metres read are as narrow or narrower. " +
				"Many towns have classes only, so many streets share a place: say so, and do not call one of them the narrowest. " +
				"Within a place, the street with more metres that narrow comes first. A missing sidewalk is not ranked but counted in missing_m; unread_m is unknown.",
			inputSchema: z.object({
				town: townName,
				part: z.enum(["sidewalk", "road", "street"]).default("sidewalk").describe('"street" is the whole width between the building lines'),
				kind: z
					.enum(["surveyed", "study", "outline", "city_plan", "proposal"])
					.optional()
					.describe(
						"Kind of source. city_plan and proposal are planned widths, not the street today. Without it, the first there is of surveyed, study and outline",
					),
				offset: paging.offset,
				limit: z.number().int().min(1).max(50).default(15),
			}),
			annotations: readOnly,
		},
		async ({ town: asked, part, kind, offset, limit }) => {
			const { towns } = await readIndex();
			const { town, none } = await townOf(asked, towns);
			if (town === undefined) {
				return none;
			}
			return answer(await narrowestStreets(town, { part, kind, offset, limit }));
		},
	);

	server.registerTool(
		"worst_streets",
		{
			title: "The worst streets of a town to walk",
			description:
				"The ten streets of a town with the most metres where neither side has a wide enough sidewalk, worst first, with their widths, the source, the limits, and links to the map, to a ready letter to the municipality and to the town's report with a ready question for the municipal council. " +
				"The same list as the page /worst/<town>. Use it for questions such as where a town should start. Only towns whose sidewalks were surveyed have a list; for the others it says which do.",
			inputSchema: z.object({ town: townName, language }),
			annotations: readOnly,
		},
		async ({ town: asked, language: lang }) => {
			const { towns } = await readIndex();
			const { town, none } = await townOf(asked, towns);
			if (town === undefined) {
				return none;
			}
			const { site, worst: listed } = await readAskIndex();
			const list = listed.includes(town) ? (await readWorst(town))?.[lang] : undefined;
			if (!list) {
				return answer({
					note:
						`There is no list of worst streets for ${town}. That is not a finding about its streets. ` +
						"A list needs a survey of today's sidewalks with at least ten streets of 100 m without a good side.",
					...without(towns[town]),
					...(await forTheCouncil(town)),
					towns_with_a_list: listed,
				});
			}
			const { sources, rows, limits, name, title, rule, measured } = list;
			return answer({
				...(await origin(
					[{ town }],
					sources.map((source) => ({ source })),
				)),
				page: `${site}${lang === "el" ? "/el" : ""}/worst/${town}`,
				name,
				title,
				rule,
				measured,
				widths_are: RECORDED,
				limits,
				...(towns[town].own_finding ? { own_finding: towns[town].own_finding } : null),
				streets: rows.map((row, at) => ({
					place: at + 1,
					street_name: row.name,
					name_in_latin_letters: row.latin,
					metres_without_a_good_side: row.bad,
					of_them_without_any_sidewalk: row.none,
					widths_there: row.widths,
					map: `${site}${row.href}`,
					ready_letter: `${site}${row.href}/write`,
				})),
				...(await forTheCouncil(town)),
			});
		},
	);

	server.registerTool(
		"bad_streets_near_place",
		{
			title: "Bad streets around a school, health service or bus stop",
			description:
				"The streets within 150 m of one school, health service or bus stop where neither side has a wide enough sidewalk, with their widths, the source, the limits, and the page with a ready letter to the municipality. " +
				"Give the name, or part of it, in Greek or in Latin letters as Greek is spelled (Gymnasio, not high school). If several fit, it lists them: ask again with the id. " +
				"Without a name it lists the places of the town, those with the most such metres first. Of bus stops it has only those where both sides at the stop itself are narrow or missing.",
			inputSchema: z.object({
				town: townName,
				kind: z.enum(["school", "health", "bus_stop"]).describe('"health" is hospitals, health centres, clinics and care homes'),
				name: z
					.string()
					.min(1)
					.max(120)
					.optional()
					.describe("Name or part of it, for example 66ο Γυμνάσιο. A street beside it may be added"),
				id: z.string().max(30).optional().describe("id of one place, from the list of an answer before"),
				language,
				offset: paging.offset,
				limit: z.number().int().min(1).max(50).default(15),
			}),
			annotations: readOnly,
		},
		async ({ town: asked, kind, name, id, language: lang, offset, limit }) => {
			const { towns } = await readIndex();
			const { town, none } = await townOf(asked, towns);
			if (town === undefined) {
				return none;
			}
			const { site, [kind]: covered } = await readAskIndex();
			const spots = covered.includes(town) ? await readSpots(kind, town) : undefined;
			if (!spots) {
				return answer({
					note: `This tool has no ${kind} for ${town}. That is not a finding about its streets.`,
					...without(towns[town]),
					towns_with_this_kind: covered,
				});
			}
			const found = matching(spots, name, id);
			const general = { conditions: [conditions(town, towns[town])], places_credit: spots.credit[lang] };
			if (found.length === 1 && (name !== undefined || id !== undefined)) {
				return answer({ ...general, widths_are: RECORDED, ...spotShown(spots, await readSpot(spots, found[0]), { site, town, lang }) });
			}
			if (found.length === 0) {
				return answer({
					note:
						`Nothing of this kind fits here. That is not a finding about the streets around it: OpenStreetMap may lack the place or name it differently` +
						`${kind === "bus_stop" ? ", or the sidewalks at that stop are wide enough or unknown" : ""}. ` +
						"Try one word of the name, or leave the name out for the whole list. With coordinates, streets_in_area gives the streets around any point.",
					places_in_the_list: spots.lines.length,
				});
			}
			const some = await Promise.all(found.slice(offset, offset + limit).map((at) => readSpot(spots, at)));
			return answer({
				...general,
				note:
					"Ask again with an id for the streets, widths, sources and limits. The order follows the metres of street nearby without a good side. " +
					"More streets nearby make more metres, so it does not say which place is the worst to reach.",
				...page(found.length, offset, some.length),
				places: some.map((spot) => option(spot, lang)),
			});
		},
	);

	server.registerTool(
		"find_places",
		{
			title: "Places by name",
			description:
				"Finds a museum, station, harbour, town hall, stadium, university, sight, theatre, beach, park, square, neighbourhood, school or health service by name, in all towns with data, with its coordinates and how far the nearest mapped street is. " +
				"Use lat and lon as the middle of streets_in_area. The name can be in Greek, in Latin letters or in English, with what it is or the town beside it: Μουσείο Ακρόπολης, metro Keramikos, λιμάνι Ραφήνας. " +
				"With a town or a kind and no name, it lists those. For a name with a slip, did_you_mean has the nearest names, which are guesses. The list comes from OpenStreetMap and may not be complete. For the bad streets around a school, health service or bus stop, use bad_streets_near_place.",
			inputSchema: z.object({
				name: z.string().min(2).max(120).optional().describe("Name of the place, or what it is and where"),
				town: townName.optional(),
				kind: z
					.enum(KINDS)
					.optional()
					.describe("Only this kind. coach_station is a station of KTEL. bus_stop has only those of Agios Nikolaos and Elounda"),
				...paging,
			}),
			annotations: readOnly,
		},
		async ({ name, town: asked, kind, offset, limit }) => {
			const all_towns = name === undefined && asked === undefined;
			if (kind === "bus_stop" || (all_towns && (kind === undefined || kind === "school" || kind === "health"))) {
				const places = (await readPlaces()).filter((place) => !kind || place.kind === kind);
				const shown = places.slice(offset, offset + limit);
				return answer({
					note: "These are the places of Agios Nikolaos and Elounda only. Give a name or a town for those of all towns. bad_streets_near_place has the bus stops of other towns.",
					credit: "Municipality of Agios Nikolaos; © OpenStreetMap contributors (ODbL)",
					...page(places.length, offset, shown.length),
					places: shown.map(({ xy: [lon, lat], ...place }) => ({ ...place, lat, lon })),
				});
			}
			const { towns } = await readIndex();
			const { town, none } = asked === undefined ? {} : await townOf(asked, towns);
			if (none) {
				return none;
			}
			const itself = name === undefined ? null : await alsoATown(name, towns);
			const known_town = itself !== null && Object.keys(itself).length > 0;
			const finds = await readFinds();
			const usual = placesCalled(finds, { name, town, kind });
			const found = usual.length || name === undefined || known_town ? usual : placesCalled(finds, { name, town, kind, alone: true });
			if (found.length === 0) {
				const gone = name === undefined ? [] : await townIn(name);
				if (name !== undefined && !known_town) {
					const like = town === undefined && kind === undefined && !gone.length ? await townsLike(name, towns) : {};
					const like_a_town = Object.keys(like).length > 0;
					// beside a town that may be meant, a place that only has it in its name is left out
					const whole = like_a_town || gone.length > 0;
					const near = nearestPlaces(finds, await readWords(), { name, town, kind, whole });
					if (near.found || like_a_town) {
						const lines = await readFound(near.places.map(({ at }) => at));
						return answer({
							note: `No place in the list is called "${name}". Those under did_you_mean are the nearest names. Do not take one for the answer: ask the person whether it is meant. If a street is meant, ask find_street.${gone.length ? " A town that is not on the map has a part of this name too: if that one is meant, there is no data of its streets here, and not_on_the_map says why." : ""}`,
							credit: "© OpenStreetMap contributors (ODbL), partly by way of Overture Maps",
							total: 0,
							places: [],
							did_you_mean: {
								...like,
								...(near.found
									? { places: lines.map((row, i) => placeTold(row, near.places[i], MAX_RADIUS)), places_as_near: near.found }
									: null),
							},
							...(gone.length ? { not_on_the_map: gone } : null),
						});
					}
				}
				return answer({
					note: gone.length
						? NOT_HERE
						: "No such place in the list. OpenStreetMap may lack it or name it differently, or it is far from every mapped street. Try one word of its name, or its name in Greek. A street is found by find_street. That is not a finding about the streets around it.",
					...(gone.length ? { on_the_map: false, not_on_the_map: gone } : itself),
					total: 0,
					places: [],
				});
			}
			const some = found.slice(offset, offset + limit);
			const rows = await readFound(some.map(({ at }) => at));
			return answer({
				note:
					"nearest_mapped_street_m is in a straight line from the point here. That point is the middle of the place or a side of it, and for a neighbourhood where its name stands on the map. From 50 m on, say how far the streets of an answer are from the place. " +
					"If several places fit, choose by kind and town, or ask the person which one is meant.",
				credit: "© OpenStreetMap contributors (ODbL), partly by way of Overture Maps",
				...itself,
				...page(found.length, offset, some.length),
				places: rows.map((row, i) => placeTold(row, some[i], MAX_RADIUS)),
			});
		},
	);

	server.registerTool(
		"street_model",
		{
			title: "Streets to build in 3D",
			description:
				`Street lines in local metres with road, left and right sidewalk widths, for games and 3D models. The box can be up to ${MAX_SIDE} by ${MAX_SIDE} m. ` +
				"x runs east and z south (y up). Give the same origin for every box so that they fit together. Lines are never cut at the edge of the box, so neighbouring boxes repeat some: use the id. " +
				'"recorded" is the data, with ranges and gaps as they are. "suggested" is one width to draw and is not data.',
			inputSchema: z.object({
				south: point.lat.describe("Southern edge, latitude"),
				west: point.lon.describe("Western edge, longitude"),
				north: point.lat.describe("Northern edge, latitude"),
				east: point.lon.describe("Eastern edge, longitude"),
				origin_lat: point.lat.optional().describe("Latitude of x = 0, z = 0. Without it, the middle of the box"),
				origin_lon: point.lon.optional().describe("Longitude of x = 0, z = 0"),
				offset: paging.offset,
				limit: z.number().int().min(1).max(250).default(40),
				language: places_language,
			}),
			annotations: readOnly,
		},
		async ({ south, west, north, east, origin_lat, origin_lon, offset, limit, language: lang }) => {
			const box = { south, west, north, east };
			const zero = { lat: origin_lat ?? (south + north) / 2, lon: origin_lon ?? (west + east) / 2 };
			const here = scale((south + north) / 2);
			const [wide, high] = [(east - west) * here.lon, (north - south) * here.lat];
			if (!(wide > 0 && high > 0)) {
				return refuse("north must be above south, and east to the right of west.");
			}
			if (wide > MAX_SIDE + 1 || high > MAX_SIDE + 1) {
				return refuse(
					`That box is ${Math.round(wide)} by ${Math.round(high)} m. Ask for at most ${MAX_SIDE} by ${MAX_SIDE} m at a time, with the same origin.`,
				);
			}
			const inside = (await readBox(box)).filter(({ line }) => touches(line, box)).toSorted((a, b) => (a.id < b.id ? -1 : 1));
			const shown = inside.slice(offset, offset + limit);
			const metres = scale(zero.lat);
			const where = await placed(nameless(shown), lang);
			return answer({
				...(await origin(
					inside,
					shown.flatMap(({ widths }) => widths),
					shown,
				)),
				...(inside.length ? null : { note: "No street in the dataset here. That does not mean that there is none." }),
				coordinates: {
					origin: zero,
					metres_per_degree: metres,
					x: "(lon - origin.lon) * metres_per_degree.lon, east",
					z: "(origin.lat - lat) * metres_per_degree.lat, south",
					left_of_line: "for a step (dx, dz) along the line, left is towards (dz, -dx)",
				},
				suggested_widths: RULES,
				...page(inside.length, offset, shown.length),
				stretches: shown.map((stretch) => ({ ...model(zero)(stretch), ...where.get(stretch.id) })),
			});
		},
	);
	return server;
}

/** A stretch as a builder needs it. */
function model(zero: { lat: number; lon: number }) {
	return (stretch: Stretch) => {
		const { road, left, right } = suggestions(stretch);
		const line: Array<Metres> = flat(stretch.line, zero);
		return {
			id: stretch.id,
			town: stretch.town,
			...filled({
				street_name: stretch.street_name,
				road_class: stretch.road_class,
				on_foot: stretch.on_foot,
				lies_in: stretch.lies_in,
				rebuilt_by: stretch.rebuilt_by,
				rebuilt_part: stretch.rebuilt_part,
				rebuilt_source: stretch.rebuilt_source,
			}),
			line,
			recorded: {
				road: stretch.road,
				sidewalk_left: stretch.sidewalk_left,
				sidewalk_right: stretch.sidewalk_right,
				planned: stretch.planned,
				widths: stretch.widths.map(filled),
				...(stretch.marks ? { marks: stretch.marks } : null),
			},
			suggested: {
				road_m: road.width_m,
				sidewalk_left_m: left.width_m,
				sidewalk_right_m: right.width_m,
				because: { road: road.because, sidewalk_left: left.because, sidewalk_right: right.because },
			},
		};
	};
}

const handler = createMcpHandler(buildServer, {
	responseMode: "json",
	maxRequestBodySize: MAX_BODY,
	maxSubscriptions: 0, // the tools change only with a new version, so nobody has to keep a connection open for news
	onerror: (error) => console.warn(JSON.stringify({ message: error.message, place: "/mcp" })),
});

const CORS = {
	"Access-Control-Allow-Origin": "*",
	"Access-Control-Allow-Methods": "POST, OPTIONS",
	"Access-Control-Allow-Headers": "Content-Type, Accept, MCP-Protocol-Version, Mcp-Method, Mcp-Name, Mcp-Session-Id",
	"Access-Control-Expose-Headers": "Retry-After, MCP-Protocol-Version",
	"Access-Control-Max-Age": "86400",
};
const problem = (status: number, code: number, message: string, headers = {}) =>
	Response.json({ jsonrpc: "2.0", id: null, error: { code, message } }, { status, headers: { ...CORS, ...headers } });

/** Several questions in one request would count as one, and together need more than the 10 ms. The start of the body tells. */
async function isBatch(request: Request): Promise<boolean> {
	const body: ReadableStream<Uint8Array> | null = request.clone().body;
	const reader = body?.getReader();
	if (!reader) {
		return false;
	}
	const { value } = await reader.read();
	reader.cancel().catch(() => undefined);
	return /^\s*(?:\[|$)/.test(new TextDecoder().decode(value));
}

/** A page of any site may ask, because the data is public and nobody signs in. What is not a site is refused. */
function comesFromASite(origin: string | null): boolean {
	return origin === null || /^https?:$/.test(URL.parse(origin)?.protocol ?? "");
}

export async function serveMcp(request: Request): Promise<Response> {
	if (request.method === "OPTIONS") {
		return new Response(null, { status: 204, headers: CORS });
	}
	if (request.method === "GET" && request.headers.get("Accept")?.includes("text/html")) {
		return Response.redirect(GUIDE, 302); // somebody opened the address in a browser
	}
	if (!comesFromASite(request.headers.get("Origin"))) {
		return problem(403, -32_000, "This Origin is not allowed.");
	}
	// the address is only counted for a minute, never stored
	const { success } = await env.ASKS.limit({ key: visitorOf(request) });
	if (!success) {
		return problem(
			429,
			-32_000,
			`Too many requests. Wait a minute, or read whole towns under /data/v1/towns/, which have no limit: ${GUIDE}`,
			{
				"Retry-After": "60",
			},
		);
	}
	if (await isBatch(request)) {
		return problem(400, -32_600, "Send one question in each request.");
	}
	const response = await handler.fetch(request);
	const headers = new Headers(response.headers);
	for (const [name, value] of Object.entries(CORS)) {
		headers.set(name, value);
	}
	return new Response(response.body, { status: response.status, headers });
}
