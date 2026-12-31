import type { Finds, TownNames } from "./open-data.ts";
import { placesWith, plain, sound, WHOLE_SCORE, wordsFor } from "./places.ts";
import type { Hit } from "./places.ts";
import { cost, HALF, SHOWN } from "./streets.ts";

/** The places and towns nearest to a name that none has, to be offered and never taken for the answer. The rules are those of site/guess.js: the first letter must be right, a short word may only have another ending, and every typed word must be near a word of the place. */

const WHOLE = 2; // slips in all words together, for a name that is typed whole
const PART = 1;
const pairs = (typed: string) => {
	const all = [typed, typed.replaceAll(/x/gi, "h")].map((text) => wordsFor(text).map((word): [string, string] => [word, sound(word)]));
	return all[0].map((pair, i) => (all[1][i][1] === pair[1] ? [pair] : [pair, all[1][i]]));
};

/** words: from readWords(). whole: only places of which the whole name was typed. */
export function nearestPlaces(
	finds: Finds,
	words: Record<string, string>,
	{ name, town, kind, whole = false }: { name: string; town?: string; kind?: string; whole?: boolean },
): { found: number; places: Array<Hit> } {
	const typed = pairs(name);
	const costs = typed.map((ways) => {
		const near = new Map<string, number>();
		for (const heard in words) {
			// most words begin with another letter, and only the others are compared
			const written = words[heard];
			if (ways.some(([one, sounds]) => heard[0] === sounds[0] || written[0] === one[0] || written.includes(` ${one[0]}`))) {
				const least = Math.min(...ways.flatMap((way) => written.split(" ").map((other) => cost(way, other, heard))));
				if (least < Infinity) {
					near.set(heard, least);
				}
			}
		}
		return near;
	});
	if (typed.length === 0 || costs.some((near) => near.size === 0)) {
		return { found: 0, places: [] };
	}
	const hits = placesWith(
		finds,
		{ town, kind, alone: true },
		costs.map((near) => [...near.keys()]),
	).flatMap(({ score, ...hit }) => {
		const own = [...finds.names[hit.at].split(/[ ,|]+/), ...finds.towns[hit.town], ...finds.kinds[hit.kind]];
		const sum = costs.reduce((so_far, near) => so_far + Math.min(...own.map((word) => near.get(word) ?? Infinity)), 0);
		return sum <= (score >= WHOLE_SCORE ? WHOLE : whole ? -1 : PART) ? [{ ...hit, score, sum }] : [];
	});
	const least = Math.min(...hits.map(({ sum }) => sum));
	const best = hits.filter(({ sum }) => sum <= least + HALF).toSorted((a, b) => a.sum - b.sum || b.score - a.score || a.at - b.at);
	return {
		found: best.length,
		places: best.slice(0, SHOWN).map(({ at, town: its_town, kind: its_kind }) => ({ at, town: its_town, kind: its_kind })),
	};
}

/** The towns with data, and the numbers of those that are not on the map, whose whole name is nearest to the typed one. titles: the names of each town with data. */
export function nearestTowns(
	{ known, missing, places }: TownNames,
	titles: Array<[town: string, names: Array<string>]>,
	typed: string,
): { towns: Array<string>; missing: Array<number> } {
	const asked = pairs(typed);
	const starts = new Set(asked.flatMap((ways) => ways.flatMap(([word, heard]) => [word[0], heard[0]])));
	/** The slips of a name, whose words are given as they are written and as they sound. */
	const near = (own: Array<[string, string]>) => {
		const used = new Set<number>();
		let sum = own.length === asked.length && own.length > 0 ? 0 : Infinity;
		for (let i = 0; i < asked.length && sum < Infinity; i += 1) {
			const each = own.map(([word, heard], n) => (used.has(n) ? Infinity : Math.min(...asked[i].map((way) => cost(way, word, heard)))));
			const least = Math.min(...each);
			used.add(each.indexOf(least));
			sum += least;
		}
		return sum;
	};
	const as_heard = (key: string) => (starts.has(key[0]) || key.includes(" ") ? near(key.split(" ").map((word) => [word, word])) : Infinity);
	const as_written = (names: Array<string>) =>
		Math.min(...names.map((name) => (starts.has(plain(name)[0]) ? near(wordsFor(name).map((word) => [word, sound(word)])) : Infinity)));
	const all: Array<{ town?: string; at?: number; sum: number }> = [];
	for (const key in known) {
		const sum = as_heard(key);
		if (sum <= WHOLE) {
			all.push(...(known[key] ?? []).map((town) => ({ town, sum })));
		}
	}
	for (const key in missing) {
		const sum = as_heard(key);
		if (sum <= WHOLE) {
			all.push(...(missing[key] ?? []).map((at) => ({ at, sum })));
		}
	}
	all.push(
		...titles.map(([town, names]) => ({ town, sum: as_written(names) })),
		...places.map(([en, el], at) => ({ at, sum: as_written([en, el]) })),
	);
	const least = Math.min(...all.map(({ sum }) => sum));
	const best = all.filter(({ sum }) => sum <= WHOLE && sum <= least + HALF).toSorted((a, b) => a.sum - b.sum);
	return {
		towns: [...new Set(best.flatMap(({ town }) => (town === undefined ? [] : [town])))].slice(0, SHOWN),
		missing: [...new Set(best.flatMap(({ at }) => (at === undefined ? [] : [at])))].slice(0, SHOWN),
	};
}
