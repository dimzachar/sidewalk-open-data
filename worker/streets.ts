import type { StreetNames } from "./open-data.ts";
import { plain, sound, spellings } from "./places.ts";

/** Finds the streets of one town by name: in Greek or in Latin letters, cut short, without a first name, or with a slip. The rules are those of the search box, site/find.js and site/guess.js. */

const EXTRA = new Set("οδοσ odos street road rd λεωφοροσ λεωφ leoforos leof avenue ave av boulevard blvd".split(" "));
/** "St" or "Str" behind a name says that it is a street. Not in "St George" or "1 st", nor in "Str. Karaiskaki", a general, nor where a street has it in its name, as Βολάνη Στ. */
const ST = /(?<=\p{L}[\s,.]+)str?\.?(?=[\s,]|$)/giu;
const MONTHS: Record<string, string | undefined> = {
	january: "ιανουαριου",
	february: "φεβρουαριου",
	march: "μαρτιου",
	april: "απριλιου",
	may: "μαιου",
	june: "ιουνιου",
	july: "ιουλιου",
	august: "αυγουστου",
	september: "σεπτεμβριου",
	october: "οκτωβριου",
	november: "νοεμβριου",
	december: "δεκεμβριου",
};
const KIND = new Set(["παροδοσ", "πλατεια", "parodos", "platia"]); // says nothing about whose name it has
const HOUSE = /^\d{1,5}[a-zα-ω]?$/;
const LONGEST_CUT = 6;
const SHORT_FIRST = 4;

interface Read {
	words: Array<string>;
	/** Whether a full stop cuts the word short, or could: people leave it out, as in "Ελ Βενιζέλου". */
	cut: Array<boolean>;
}
function read(typed: string): Read {
	const all = [...plain(typed).matchAll(/([\p{L}\p{N}]+)(\.?)/gu)].map(([, word, dot]) => ({ word, dot }));
	const own = all.filter(({ word }) => !EXTRA.has(word));
	const used = own.length ? own : all;
	const dated = used.some(({ word }) => /^\d/.test(word)); // "may" also starts Greek names
	return {
		words: used.map(({ word }) =>
			word === "square" ? "πλατεια" : (dated && MONTHS[word]) || word.replace(/^(\d+)(?:st|nd|rd|th)$/, "$1"),
		),
		cut: used.map(
			({ word, dot }, i) =>
				!/\d/.test(word) && word.length <= LONGEST_CUT && (dot !== "" || (i < used.length - 1 && word.length <= SHORT_FIRST)),
		),
	};
}

/** The typed words, with each cut word and the word it stands for made the same: "Ελ." fits Ελευθερίου, and "Ελευθερίου" a street that is written "Ελ. Βενιζέλου". One whole word must fit a whole word of the street. */
function uncut(own: Array<string>, own_cut: Array<number>, asked: Array<string>, cut: Array<boolean>): Array<string> {
	const anchored = () =>
		asked.some(
			(word, i) =>
				word.length > 2 &&
				!KIND.has(word) &&
				own.some((other, n) => !own_cut.includes(n) && (other === word || (!cut[i] && other.startsWith(word)))),
		);
	if (asked.length < 2 || !(own_cut.length || cut.includes(true)) || !anchored()) {
		return asked;
	}
	const free = new Set(own.keys());
	const take = (fits: (other: string, n: number) => boolean) => {
		const at = [...free].find((n) => fits(own[n], n));
		if (at === undefined) {
			return undefined;
		}
		free.delete(at);
		return own[at];
	};
	const same = asked.map((word) => take((other) => other === word));
	return asked.map((word, i) => {
		if (same[i] !== undefined) {
			return word;
		}
		if (cut[i]) {
			return take((other) => other.startsWith(word)) ?? word;
		}
		return own.some((other) => other.startsWith(word)) ? word : (take((other, n) => own_cut.includes(n) && word.startsWith(other)) ?? word);
	});
}

export interface Street {
	name: string;
	latin: string;
	/** Its second name, when that is the one that fits. */
	second?: string;
	/** The whole name was asked for, and not only a part of it. */
	full: boolean;
	/** Each word that was asked for is a whole word of the name, and one of them more than "square". */
	whole?: boolean;
}
interface Ranked extends Street {
	rank: number;
	size: number;
}

/** The streets that have every word asked for, or the word of the town beside it, the likeliest first: the whole name, then whole words, and then the longer street. */
function look({ town, streets }: StreetNames, { words, cut }: Read): Array<Street> {
	const heard = words.map((word) => spellings(word));
	const ways = [
		{ at: 2 as const, asked: words, cut },
		{ at: 3 as const, asked: heard.map((some) => some[0]), cut },
		...(heard.some((some) => some.length > 1) ? [{ at: 3 as const, asked: heard.map((some) => some.at(-1) ?? ""), cut }] : []),
	];
	// "Λ. Αλεξάνδρας" is an avenue, and "Λ. Κατσώνη" is Λάμπρος
	if (words.length > 1 && /^[λl]$/.test(words[0])) {
		ways.push(...ways.slice(0, 2).map((way) => ({ ...way, asked: way.asked.slice(1), cut: cut.slice(1) })));
	}
	const best = new Map<string, Ranked>();
	for (const street of streets) {
		const [name, latin, , , size, own_cut, second] = street;
		let rank = 0;
		let solid = false;
		for (const way of ways) {
			const text = ` ${street[way.at]}`;
			// few streets have any of the words, so the others are passed over quickly
			if (!way.asked.some((word) => text.includes(` ${word}`)) && !own_cut.length) {
				continue;
			}
			const own = street[way.at].split(" ");
			const asked = uncut(own, own_cut, way.asked, way.cut);
			const mine = asked.filter((word) => own.some((other) => other.startsWith(word)));
			const others = asked.flatMap((word, i) =>
				mine.includes(word) ? [] : [way.at === 3 ? word : heard[i + words.length - asked.length][0]],
			);
			if (!mine.length || !others.every((word) => town.some((other) => other.startsWith(word)))) {
				continue;
			}
			const begun = (other: string) => mine.some((word) => other.startsWith(word));
			const full = own.every((other) => asked.includes(other));
			const whole = mine.every((word) => own.includes(word));
			solid ||= whole && mine.some((word) => word.length > 2 && !KIND.has(word));
			rank = Math.max(rank, full ? 5 : whole ? 4 : begun(own[0]) || begun(own.at(-1) ?? "") ? 2 : 1);
		}
		const had = best.get(name);
		if (rank && (!had || rank > had.rank)) {
			best.set(name, { name, latin, second, full: rank === 5, whole: solid, rank, size });
		}
	}
	return [...best.values()]
		.toSorted((a, b) => b.rank - a.rank || b.size - a.size)
		.map(({ name, latin, second, full, whole }) => ({ name, latin, full, whole, ...(second ? { second } : null) }));
}

interface Called {
	found: Array<Street>;
	/** The neighbourhood that was typed behind the street, as it sounds. */
	area?: string;
}
/** What fits when the words behind the street are a neighbourhood or a region of the town, as in "Φωκίωνος Νέγρη Κυψέλη". Asked only when nothing fits without it, and the words of the street must be whole. */
function beside(names: StreetNames, asked: Read): Called {
	const heard = new Set(asked.words.flatMap(spellings));
	const there = names.areas.filter((area) => area.split(" ").every((word) => heard.has(word)));
	for (const area of [undefined, ...there.toSorted((a, b) => b.length - a.length)]) {
		const town = [...names.town, ...names.regions, ...(area?.split(" ") ?? [])];
		const found = look({ ...names, town }, asked).filter(({ whole }) => whole);
		if (found.length) {
			return { found, ...(area === undefined ? null : { area }) };
		}
	}
	return { found: [] };
}

/** The streets with that name, and the house number that was left out, which no street of the map has. A number that comes first is part of a name, as in "28 Οκτωβρίου". */
export function streetsCalled(names: StreetNames, typed: string): Called & { number?: string } {
	const literally = look(names, read(typed));
	const short = typed.replaceAll(ST, "");
	const asked = read(short);
	const found = short === typed || literally.some(({ full, latin }) => full && /\bstr?\b/i.test(latin)) ? literally : look(names, asked);
	if (found.length) {
		return { found };
	}
	const near = beside(names, asked);
	if (near.found.length) {
		return near;
	}
	const kept = asked.words.flatMap((word, i) => (i > 0 && HOUSE.test(word) ? [] : [i]));
	if (kept.length === asked.words.length) {
		return { found };
	}
	const without = { words: kept.map((i) => asked.words[i]), cut: kept.map((i) => asked.cut[i]) };
	const number = asked.words.filter((_, i) => !kept.includes(i)).join(" ");
	const those = look(names, without);
	return those.length ? { found: those, number } : { ...beside(names, without), number };
}

export const SHOWN = 5;
const ONE = 6; // letters: a word may have one slip from ONE on, and two from TWO on
const TWO = 12;
export const HALF = 0.5; // another ending, as Ερμός for Ερμού. A name that is more than this worse than the nearest one is left out
const stem = (heard: string) => heard.replace(/(?:us|un|os|on|as|is|es|u|o|a|i|e)$/, "");

/** How many letters must be added, left out, changed or swapped with the next one to make b of a, or Infinity when there are more than most. */
function slips(a: string, b: string, most: number): number {
	if (Math.abs(a.length - b.length) > most) {
		return Infinity;
	}
	let before: Array<number> = [];
	let last = Array.from({ length: b.length + 1 }, (_, j) => j);
	for (let i = 1; i <= a.length; i += 1) {
		const row = [i];
		for (let j = 1; j <= b.length; j += 1) {
			row[j] = Math.min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
			if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
				row[j] = Math.min(row[j], before[j - 2] + 1);
			}
		}
		if (Math.min(...row) > most) {
			return Infinity;
		}
		before = last;
		last = row;
	}
	return last[b.length] <= most ? last[b.length] : Infinity;
}
function slip(a: string, b: string): number {
	const long = Math.max(a.length, b.length);
	return a[0] !== b[0] || long < ONE || (a.startsWith(b) && /[aeiouαεηιουω]$/.test(a)) ? Infinity : slips(a, b, long < TWO ? 1 : 2);
}
/** What it costs to read a typed word as another: 0 for the same, Infinity when it is another word. */
export function cost([typed, heard]: [string, string], word: string, other: string): number {
	if (heard === other) {
		return 0;
	}
	if ((heard[0] !== other[0] && typed[0] !== word[0]) || /\d/.test(typed + word)) {
		return Infinity;
	}
	const own = stem(heard);
	return own.length > 2 && own === stem(other) ? HALF : Math.min(slip(heard, other), slip(typed, word));
}

/** The names nearest to one that no street has, to be offered and never taken for the answer. Its first letter must be right, and the last word of the name must be meant, because many streets share a first name. */
export function nearestNames({ town, streets }: StreetNames, typed: string): Array<Street> {
	const { words } = read(typed.replaceAll(ST, ""));
	const asked = words.filter((word, i) => i === 0 || !HOUSE.test(word)).map((word): [string, string] => [word, sound(word)]);
	const costs = asked.map(() => new Map<string, number>());
	const of = (i: number, word: string, heard: string) => {
		const known = costs[i].get(word) ?? cost(asked[i], word, heard);
		costs[i].set(word, known);
		return known;
	};
	const in_town = asked.map((_, i) => Math.min(Infinity, ...town.map((heard) => of(i, heard, heard))));
	const best = new Map<string, Street & { cost: number; size: number }>();
	for (const [name, latin, text, sounds, size, , second] of streets) {
		const [own, heard] = [text.split(" "), sounds.split(" ")];
		const used = new Set<number>();
		let sum = 0;
		for (let i = 0; i < asked.length && sum < Infinity; i += 1) {
			let [least, at] = [in_town[i], -1];
			for (const [n, word] of own.entries()) {
				const its = of(i, word, heard[n]);
				if (its < Infinity && its <= least && !used.has(n)) {
					[least, at] = [its, n];
				}
			}
			if (at >= 0) {
				used.add(at);
			}
			sum += least;
		}
		const full = used.size === own.length;
		const had = best.get(name);
		if (used.has(own.length - 1) && sum <= (full ? 2 : 1) && (!had || sum < had.cost)) {
			best.set(name, { name, latin, full, cost: sum, size: size * (full ? 2 : 1), ...(second ? { second } : null) });
		}
	}
	const found = [...best.values()];
	const least = Math.min(...found.map((one) => one.cost));
	return found
		.filter((one) => one.cost <= least + HALF)
		.toSorted((a, b) => a.cost - b.cost || b.size - a.size)
		.slice(0, SHOWN);
}
