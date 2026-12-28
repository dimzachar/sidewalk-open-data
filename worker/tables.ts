import { env } from "cloudflare:workers";

// scripts/pack_tables.py puts so many pages of a town into one file, and says how
const PAGES = 5;

/** /streets/<en|el>/<town>/<page>: the streets as text, taken out of a file with several pages. Everything else about them is as for a page that is a file. */
export async function serveTable(request: Request, { pathname, search }: URL): Promise<Response> {
	const found = /^\/streets\/(en|el)\/([a-z-]+)\/(\d{1,2}-)?(\d{1,3})(\.html|\/)?$/.exec(pathname);
	if (!found || (request.method !== "GET" && request.method !== "HEAD")) {
		return env.ASSETS.fetch(request);
	}
	const [, lang, town, part = "", page, end] = found;
	const known = request.headers.get("If-None-Match");
	const file = await env.ASSETS.fetch(`https://assets.local/tables/${town}/${part}${Math.floor((Number(page) - 1) / PAGES)}.txt`, {
		headers: known && !end ? { "If-None-Match": known } : undefined,
	});
	const headers = new Headers(file.headers); // with the ETag of the file it lies in
	headers.delete("Content-Length");
	headers.set("Content-Type", "text/html; charset=utf-8");
	if (file.status === 304) {
		return new Response(null, { status: 304, headers });
	}
	if (!file.ok || !file.headers.get("Content-Type")?.startsWith("text/plain")) {
		await file.body?.cancel();
		return env.ASSETS.fetch(request); // the page for a wrong address
	}
	const bytes = new Uint8Array(await file.arrayBuffer());
	const line = bytes.indexOf(10);
	const pages = await new Response(bytes.subarray(0, line)).json<Record<string, [start: number, length: number] | undefined>>();
	const at = pages[`${lang}/${part}${page}`];
	if (!at) {
		return env.ASSETS.fetch(request);
	}
	if (end) {
		// Cloudflare leads /page.html and /page/ to /page
		return new Response(null, { status: 307, headers: { Location: pathname.slice(0, -end.length) + search } });
	}
	const start = line + 1 + at[0];
	return new Response(bytes.subarray(start, start + at[1]), { headers });
}
