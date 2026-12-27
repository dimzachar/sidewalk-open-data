/**
 * Who is asking, to count requests within a minute. It is never stored.
 * An IPv6 connection usually has 2^64 addresses to choose from, so those count as one visitor.
 * `groups` is how many of the eight groups of an IPv6 address are looked at. Fewer take more addresses together.
 */
export function visitorOf(request: Request, groups = 4): string {
	const address = request.headers.get("CF-Connecting-IP") ?? "unknown";
	if (!address.includes(":") || address.includes(".")) {
		return address;
	}
	const [start, end = ""] = address.split("::");
	const [before, after] = [start, end].map((half) => half.split(":").filter(Boolean));
	const zeros = address.includes("::") ? Array.from({ length: 8 - before.length - after.length }, () => "0") : [];
	const first = [...before, ...zeros, ...after].slice(0, groups);
	return `${first.map((group) => Number.parseInt(group, 16).toString(16)).join(":")}::/${16 * groups}`;
}
