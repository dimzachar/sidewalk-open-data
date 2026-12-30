import type { Language, Spot, Spots } from "./open-data.ts";

/** Finds one school, health service or bus stop by name, and tells what its page says. The figures are those of the page: scripts/build_ask.py. */

const idOf = ({ at }: Spot): string => at.join("-");

/** As words() in scripts/build_ask.py: the words of a name without accents, and its numbers without their ending, so that 66ο, 66o and 66 are one. */
function wordsOf(text: string): Array<string> {
	const plain = text.normalize("NFD").replaceAll(/\p{M}/gu, "").toLowerCase().replaceAll("ς", "σ");
	return (plain.match(/\d+|\p{L}+/gu) ?? []).filter(
		(word, at, all) => !(at > 0 && /^\d/.test(all[at - 1]) && /^(?:[οηαo]|os|st|nd|rd|th|οσ)$/.test(word)),
	);
}
const isNumber = (word: string) => /^\d/.test(word);
/** A number has to be the same, since 6 is not 66. Of a word the start is enough. */
const fits = (wanted: Array<string>, there: Array<string>) =>
	wanted.every((word) => there.some((other) => (isNumber(word) ? other === word : other.startsWith(word))));

/** The numbers of the places that fit a name or an id, or of all. Those with the most metres without a good side come first, as in the file. */
export function matching({ finds, lines }: Spots, name?: string, id?: string): Array<number> {
	const all = [...lines.keys()];
	if (id !== undefined) {
		const at = `[${id.trim().replace("-", ",")}]`; // its point, or another one that it had before ("was")
		return /^[\d.]+-[\d.]+$/.test(id.trim()) ? all.filter((i) => lines[i].includes(at)) : [];
	}
	if (name === undefined) {
		return all;
	}
	const wanted = wordsOf(name);
	if (wanted.length === 0) {
		return [];
	}
	const found = all.filter((i) => {
		const [greek, latin, beside] = finds[i];
		return [greek, latin].some((words) => fits(wanted, [...words, ...beside]));
	});
	const whole = found.filter((i) => finds[i].slice(0, 2).some((words) => words.join(" ") === wanted.join(" ")));
	return whole.length === 1 ? whole : found;
}

const nameOf = ({ name, latin, by, stop }: Spot) => ({
	name: name ?? "without a name on the map",
	...(latin && latin !== name ? { name_in_latin_letters: latin } : null),
	...(by ? { nearest_street: by } : null),
	...(typeof stop?.[0] === "string" ? { on_street: stop[0] } : null),
});

/** One line of a list to choose from. */
export const option = (spot: Spot, lang: Language): object => ({
	id: idOf(spot),
	...nameOf(spot),
	...(spot.next ? { municipality: spot.next[lang] } : null),
	metres_without_a_good_side: spot.metres[0],
	not_known_well_enough_m: spot.metres[3],
});

/** One place with the streets around it that have no good side. */
export function shown(spots: Spots, spot: Spot, { site, town, lang }: { site: string; town: string; lang: Language }): object {
	const [bad, none, fine, unknown] = spot.metres;
	const missing = (metres: number) => (spots.says_none ? { of_them_without_any_sidewalk: metres } : null);
	const own = `${site}/${spots.page}`;
	const map = `${site}${lang === "el" ? "/el" : "/"}#`;
	return {
		id: idOf(spot),
		...nameOf(spot),
		town: spots.name[lang],
		...(spot.next
			? {
					municipality: spot.next[lang],
					important: `It stands in the municipality next door. Only the streets in ${spots.name.en} are counted.`,
				}
			: null),
		lat: spot.at[0],
		lon: spot.at[1],
		...(spot.streets.length
			? { page_with_the_ready_letter: `${own}/${town}/${idOf(spot)}`, finding: `${bad} ${lang === "el" ? "μ." : "m"} ${spots.say[lang]}` }
			: {
					page: `${own}#${town}/${spot.at.join()}`,
					note: `No street within ${spots.near} m is known to have only narrow or missing sidewalks, so there is no letter. This does not say that the way to it is good.`,
				}),
		...(spot.stop ? { sidewalks_at_the_stop_on_each_side: spots.widths[spot.stop[1]][lang] } : null),
		[`metres_of_street_within_${spots.near}_m`]: {
			without_a_good_side: bad,
			...missing(none),
			with_a_wider_sidewalk_on_a_side: fine,
			not_known_well_enough: unknown,
		},
		narrow_means_up_to_m: spots.limit,
		streets: spot.streets.map(([name, metres, without, widths, at]) => ({
			...(typeof name === "string" ? { street_name: name } : { street_name: "without a name", ...(name ? { where: name[lang] } : null) }),
			metres_without_a_good_side: metres,
			...missing(without),
			widths_there: spots.widths[widths][lang],
			map: map + at,
		})),
		sources: spot.sources.map((at) => ({
			title: spots.sources[at][lang],
			url: spots.sources[at].url,
			data_of: spots.sources[at].year || "year not stated",
		})),
		limits: spots.limits[lang],
	};
}
