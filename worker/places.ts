import type { Finds, Found } from "./open-data.ts";

/** Finds a place by name, as the search box of the site does, in the files of scripts/ask_places.py. Nothing here knows a town or a kind of place. */

const GREEK = "αβγδεζηικλμνξοπρστυφω";
const LATIN = "avgdeziiklmnxoprstyfo";
const STEPS: Array<[RegExp, string]> = [
	[/ch/g, "h"],
	[/c/g, "k"],
	[/ph/g, "f"],
	[/ks/g, "x"],
	[/o[uy]/g, "u"],
	[/([ae])[uy]/g, "$1v"],
	[/ai/g, "e"],
	[/[eo]i/g, "i"],
	[/y/g, "i"],
	[/nt/g, "d"],
	[/mp/g, "b"],
	[/n(?=[gxh])/g, "g"],
	[/gk/g, "g"],
	[/w/g, "o"],
	[/v/g, "f"],
	[/([a-z])\1+/g, "$1"],
];
const LITTLE = new Set("ο η το οι τα του τησ των στο στη στην the of at in".split(" "));
const MUNICIPALITY = new Set(["δημοσ", "municipality"]);
const LONG = 6; // letters: from here on a word may have another ending, when nothing was found as it was typed

/** "Θεσ/νίκη" and "Κων/νου", as in site/towns.js. */
const SHORT: Array<[RegExp, string]> = [
	[/(?<![α-ω])θεσσ?[/.\s]+νικη/g, "θεσσαλονικη"],
	[/(?<![a-z])thess?[/.\s]+niki/g, "thessaloniki"],
	[/(?<![α-ω])αλεξ[/.\s]+πολη/g, "αλεξανδρουπολη"],
	[/(?<![α-ω])κων[/.\s]+νου(?![α-ω])/g, "κωνσταντινου"],
	[/(?<![α-ω])κων[/.\s]+πολ(?=[εη])/g, "κωνσταντινουπολ"],
	[/(?<![a-z])kon[/.\s]+nou(?![a-z])/g, "konstantinou"],
	[/(?<![a-z])kon[/.\s]+pol(?=[ei])/g, "konstantinoupol"],
	[/(?<![α-ω])κων\/(ν?ο?|πο?λ?)$/, "κωνσταντιν"],
	[/(?<![a-z])kon\/(n?o?|po?l?)$/, "konstantin"],
];
export const plain = (text: string) =>
	SHORT.reduce(
		(so_far, [from, to]) => so_far.replace(from, to),
		text.normalize("NFD").replaceAll(/\p{M}/gu, "").toLowerCase().replaceAll("ς", "σ"),
	);
/** How a name sounds, by the rules of sound() in site/towns.js, so that Χανιά, Chania and Hania are one name. */
export function sound(text: string): string {
	const letters = plain(text)
		.replaceAll("θ", "th")
		.replaceAll("χ", "h")
		.replaceAll("ψ", "ps")
		.replaceAll(/[α-ω]/g, (letter) => LATIN[GREEK.indexOf(letter)]);
	return STEPS.reduce((so_far, [from, to]) => so_far.replace(from, to), letters);
}
/** The words of a name, and its numbers without their ending, so that 66ο, 66o and 66 are one. */
const wordsOf = (text: string) =>
	(plain(text).match(/\d+|\p{L}+/gu) ?? []).filter(
		(word, at, all) => !(at > 0 && /^\d/.test(all[at - 1]) && /^(?:[οηαoia]|os|st|nd|rd|th|οσ|οι)$/.test(word)),
	);
/** x is also a common way to type χ. */
export const spellings = (word: string) => [...new Set([sound(word), sound(word.replaceAll("x", "h"))])];

/** The ways to look a whole name up in towns.json: its words as they sound, in the order of the alphabet. "Municipality of Paros" is also Paros. */
export function keysOf(name: string): Array<string> {
	const words = wordsOf(name);
	const own = words.filter((word) => !MUNICIPALITY.has(word) && word !== "of");
	return [
		...new Set(
			[words, own].flatMap((some) =>
				[0, 1].map((way) => [...new Set(some.map((word) => spellings(word).at(-way) ?? ""))].toSorted().join(" ")),
			),
		),
	].filter(Boolean);
}

export interface Hit {
	at: number;
	town: string;
	kind: string;
}

/** What a place gets when its whole name was asked for: more than all else together. */
export const WHOLE_SCORE = 4;
interface Asked {
	town?: string;
	kind?: string;
	/** Also a place that is named after its town and nothing else, as the neighbourhood Καματερό, when no town is called just that. */
	alone?: boolean;
}
/** The words to look for in the name of a place: without "the" and "of", and numbers without their ending. */
export const wordsFor = (name: string) => wordsOf(name).filter((word) => !LITTLE.has(word));
/** The places that have each asked word, in one of its ways, in their name, in what they are or in the name of their town. */
export function placesWith(
	{ kinds, towns, groups, names }: Finds,
	{ town, kind, alone = false }: Asked,
	asked: Array<Array<string>>,
): Array<Hit & { score: number }> {
	const chosen = alone || town !== undefined || kind !== undefined; // then the station Αιγάλεω is meant, and not the town
	const looked = asked.map((ways) => ways.map((way) => ({ start: ` ${way}`, exact: /^\d/.test(way) || way.length < 3 })));
	const has = (text: string) =>
		looked.map((ways) =>
			ways.some(({ start, exact }) => text.includes(start) && (!exact || `${text} `.replaceAll(",", " ").includes(`${start} `))),
		);
	const out: Array<Hit & { score: number }> = [];
	let start = 0;
	for (const [its_town, its_kind, count] of groups) {
		const from = start;
		start += count;
		if ((town !== undefined && its_town !== town) || (kind !== undefined && its_kind !== kind)) {
			continue;
		}
		const is = (there: Array<string>) =>
			asked.map((ways) => ways.some((way) => way.length > 2 && there.some((word) => word.startsWith(way) && !/^\d/.test(way))));
		const [in_town, in_kind] = [is(towns[its_town]), is(kinds[its_kind])];
		const meant = in_kind.includes(true);
		// of the town halls of Athens and its neighbours, the one that is named after Athens goes first
		const after = (own: string) => in_town.includes(true) && towns[its_town].some((word) => own.includes(` ${word}`));
		const here = town !== undefined || in_town.includes(true);
		for (let at = from; at < start; at += 1) {
			const line = names[at];
			const bar = line.indexOf("|");
			const own = bar < 0 ? line : line.slice(0, bar);
			const named = has(own);
			const beside = bar < 0 ? [] : has(line.slice(bar + 1));
			if (!asked.every((_, i) => named[i] || in_kind[i] || in_town[i] || beside[i])) {
				continue;
			}
			// a word of its own name, or what it is and where: "Λιμάνι" alone, or the name of a town alone, means no place
			if (asked.length && !named.some((yes, i) => yes && (chosen || !in_town[i])) && !((meant || beside.includes(true)) && here)) {
				continue;
			}
			const whole = own.split(",").some(
				(one) =>
					one.trim() !== "" &&
					one
						.trim()
						.split(" ")
						.every((word) => LITTLE_HEARD.has(word) || asked.some((ways) => ways.includes(word))),
			);
			out.push({ at, town: its_town, kind: its_kind, score: (whole ? WHOLE_SCORE : 0) + (meant ? 2 : 0) + (after(own) ? 1 : 0) });
		}
	}
	return out.toSorted((a, b) => b.score - a.score || a.at - b.at);
}

/** The places with every typed word in their name, in what they are or in the name of their town, the likeliest first. Without a name, all of a town or of a kind. */
export function placesCalled(finds: Finds, { name, town, kind, alone }: Asked & { name?: string }): Array<Hit> {
	const typed = wordsFor(name ?? "");
	if (name !== undefined && typed.length === 0) {
		return [];
	}
	const all = (asked: Array<Array<string>>) => placesWith(finds, { town, kind, alone }, asked);
	// Ermou starts the name of Ermoupoli, and is none of its places
	const search = (asked: Array<Array<string>>) => (alone ? all(asked).filter(({ score }) => score >= WHOLE_SCORE) : all(asked));
	const found = search(typed.map(spellings));
	// another ending, as in Ερυθρός Σταυρός for the hospital of the Ερυθρού Σταυρού
	if ((found.length && typed.length < 2) || !typed.some((word) => word.length >= LONG)) {
		return found;
	}
	const had = new Set(found.map(({ at }) => at));
	const stem = (word: string) => spellings(word).map((way) => (word.length >= LONG ? way.replace(/(?:[aeiou]s?|on)$/, "") : way));
	return [...found, ...search(typed.map(stem)).filter(({ at }) => !had.has(at))];
}
const LITTLE_HEARD = new Set([...LITTLE].map(sound));

/** One place of an answer. */
export const told = (
	[name, latin, lat, lon, away, [near_lat, near_lon], district, municipality]: Found,
	{ town, kind }: Hit,
	reach: number,
): object => ({
	name,
	...(latin && latin !== name ? { name_in_english_or_latin_letters: latin } : null),
	kind,
	town,
	...(district ? { district } : null),
	...(municipality ? { municipality: municipality.en } : null),
	lat,
	lon,
	nearest_mapped_street_m: away,
	...(away > reach
		? {
				important: `No mapped street is within ${reach} m of this place, so streets_in_area finds none around it. The nearest is about ${Math.round(away / 10) * 10} m away in a straight line, at the point below. Ask there if that helps, and say how far that is from the place.`,
				nearest_mapped_street_at: { lat: near_lat, lon: near_lon },
			}
		: null),
});
