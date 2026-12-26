/**
 * Who is asking, to count requests within a minute. It is never stored.
 * An IPv6 connection usually has 2^64 addresses to choose from, so those count as one visitor.
 */
export function visitorOf(request: Request): string {
	const address = request.headers.get("CF-Connecting-IP") ?? "unknown";
	if (!address.includes(":") || address.includes(".")) {
		return address;
	}
	const [start, end = ""] = address.split("::");
	const [before, after] = [start, end].map((half) => half.split(":").filter(Boolean));
	const zeros = address.includes("::") ? Array.from({ length: 8 - before.length - after.length }, () => "0") : [];
	const groups = [...before, ...zeros, ...after].slice(0, 4);
	return `${groups.map((group) => Number.parseInt(group, 16).toString(16)).join(":")}::/64`;
}
