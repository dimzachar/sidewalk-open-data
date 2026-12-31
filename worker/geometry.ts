import type { Box, Point, Side, Stretch, Width } from "./open-data.ts";

/** Metres per degree near a latitude. Over a few kilometres the error is a few centimetres. */
export function scale(lat: number): { lat: number; lon: number } {
	const phi = (lat * Math.PI) / 180;
	return {
		lat: 111_132.92 - 559.82 * Math.cos(2 * phi) + 1.175 * Math.cos(4 * phi),
		lon: 111_412.84 * Math.cos(phi) - 93.5 * Math.cos(3 * phi),
	};
}

export type Metres = [x: number, z: number];
const cm = (n: number) => Math.round(n * 100) / 100 || 0; // never -0

/** x runs east and z south, as in three.js with y up. */
export function flat(line: Array<Point>, origin: { lat: number; lon: number }): Array<Metres> {
	const m = scale(origin.lat);
	return line.map(([lon, lat]) => [cm((lon - origin.lon) * m.lon), cm((origin.lat - lat) * m.lat)]);
}

export function boxAround(lat: number, lon: number, radius: number): Box {
	const m = scale(lat);
	return { south: lat - radius / m.lat, north: lat + radius / m.lat, west: lon - radius / m.lon, east: lon + radius / m.lon };
}

/** The point halfway along a line. */
export function middle(line: Array<Point>): Point {
	const [lon, lat] = line[0];
	const path = flat(line, { lat, lon });
	const steps = path.slice(1).map(([x, z], i) => Math.hypot(x - path[i][0], z - path[i][1]));
	let left = steps.reduce((sum, step) => sum + step, 0) / 2;
	const i = steps.findIndex((step) => (left -= step) <= 0);
	if (i === -1 || !steps[i]) {
		return line[0];
	}
	const part = 1 + left / steps[i];
	const between = (a: number, b: number) => Math.round((a + (b - a) * part) * 1e6) / 1e6;
	return [between(line[i][0], line[i + 1][0]), between(line[i][1], line[i + 1][1])];
}

/** The point of a line that is nearest to the origin. */
export function nearest(line: Array<Metres>): Metres {
	let best: Metres = line[0] ?? [Infinity, 0];
	for (let i = 1; i < line.length; i += 1) {
		const [ax, az] = line[i - 1];
		const [bx, bz] = line[i];
		const [dx, dz] = [bx - ax, bz - az];
		const t = Math.min(1, Math.max(0, -(ax * dx + az * dz) / (dx * dx + dz * dz || 1)));
		const [x, z] = [ax + t * dx, az + t * dz];
		if (Math.hypot(x, z) < Math.hypot(...best)) {
			best = [x, z];
		}
	}
	return best;
}

/** How far a line passes from the origin. */
export const distance = (line: Array<Metres>): number => Math.hypot(...nearest(line));

/** Whether a line has any part inside the box, also when it only crosses it (Liang-Barsky). */
export function touches(line: Array<Point>, box: Box): boolean {
	return line.some(([bx, by], i) => {
		const [ax, ay] = line[Math.max(0, i - 1)];
		let [from, to] = [0, 1];
		for (const [step, room] of [
			[ax - bx, ax - box.west],
			[bx - ax, box.east - ax],
			[ay - by, ay - box.south],
			[by - ay, box.north - ay],
		] as const) {
			if (step === 0 && room < 0) {
				return false;
			}
			if (step < 0) {
				from = Math.max(from, room / step);
			} else if (step > 0) {
				to = Math.min(to, room / step);
			}
		}
		return from <= to;
	});
}

/** What a street is like today, the strongest source first. Estimates and plans never stand in for it. */
const TODAY = ["study", "surveyed", "outline", "openstreetmap"];
export function today(stretch: Stretch, part: "road" | "sidewalk", side?: Side): Array<Width> {
	return stretch.widths
		.filter((w) => w.part === part && w.state === "existing" && TODAY.includes(w.kind) && (!side || w.side === side))
		.toSorted((a, b) => TODAY.indexOf(a.kind) - TODAY.indexOf(b.kind));
}

export interface Suggestion {
	width_m: number | null;
	because:
		| "none recorded"
		| "one figure"
		| "figure inside range"
		| "middle of range"
		| "open range"
		| "copied from other side"
		| "on foot"
		| "no data";
}

/** One width to draw. It is a choice made here, not data, so it always says how it came about. */
function suggest([best, ...others]: Array<Width>): Suggestion {
	if (!best) {
		return { width_m: null, because: "no data" };
	}
	if (best.figure === "none") {
		return { width_m: 0, because: "none recorded" };
	}
	const min = best.min_m ?? null;
	const max = best.max_m ?? null;
	if (min !== null && min === max) {
		return { width_m: min, because: "one figure" };
	}
	const inside = others.find(
		(w) => w.figure === "single" && w.min_m !== undefined && w.min_m !== null && w.min_m >= (min ?? 0) && w.min_m <= (max ?? Infinity),
	);
	if (inside) {
		return { width_m: inside.min_m ?? null, because: "figure inside range" };
	}
	if (min !== null && max !== null) {
		return { width_m: cm((min + max) / 2), because: "middle of range" };
	}
	const open = max ?? min;
	if (open === null) {
		return { width_m: null, because: "no data" };
	}
	// an open end: half a metre beyond the limit that is known, or half of it when that would leave too little
	return { width_m: cm(min === null ? Math.max(open - 0.5, open / 2) : min + 0.5), because: "open range" };
}

export const RULES =
	"Suggested widths are a choice made by this server so that something can be drawn. They are not data: never publish them as widths of a real street. " +
	"One figure is used as it is. A range gives a more exact figure that lies inside it, or else its middle. " +
	"An open range gives half a metre beyond the known limit. An unknown sidewalk copies the other side. Where nothing is known the suggestion is null: decide yourself.";

export function suggestions(stretch: Stretch): { road: Suggestion; left: Suggestion; right: Suggestion } {
	const road = suggest(today(stretch, "road"));
	if (stretch.on_foot) {
		const none: Suggestion = { width_m: null, because: "on foot" };
		return { road, left: none, right: none };
	}
	const left = suggest(today(stretch, "sidewalk", "left"));
	const right = suggest(today(stretch, "sidewalk", "right"));
	const copy = (own: Suggestion, other: Suggestion): Suggestion =>
		own.width_m === null && other.width_m !== null ? { width_m: other.width_m, because: "copied from other side" } : own;
	return { road, left: copy(left, right), right: copy(right, left) };
}
