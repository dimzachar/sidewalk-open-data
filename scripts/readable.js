/* Finds the place of a fault in the readable code. The scripts that visitors get have no line breaks (scripts/build_versions.py), so a fault says "route.js:1:20417".
   Usage: node scripts/readable.js <place>      in a build of the fault's own version: git checkout <version> && npm run build
   A place in the page itself starts with "page", or with "el" for the Greek one. A feature may be given without its folder, as the fault has it. */
import { existsSync, readFileSync } from "node:fs";
import { SourceMap } from "node:module";

const [, name, line, column] = /^(.+?):(\d+):(\d+)$/.exec(process.argv[2] ?? "") ?? [];
const maps = new URL("../.maps/", import.meta.url);
const inside = { page: "index.html", el: "el.html" }[name];
const file = (inside ? [`${inside}-${line}`] : [name, `features/${name}`]).find((f) => existsSync(new URL(`${f}.map`, maps)));
if (!name || !file) {
	process.stderr.write(
		`${name ? `No script of this build is at ${process.argv[2]}` : "Usage: node scripts/readable.js <file>:<line>:<column>"}\n`,
	);
	process.exit(1);
}
const source = JSON.parse(readFileSync(new URL(`${file}.map`, maps), "utf8"));
const at = new SourceMap(source).findEntry(inside ? 0 : line - 1, column - 1);
process.stdout.write(`${file}, line ${at.originalLine + 1}, column ${at.originalColumn + 1}\n`);
process.stdout.write(
	`${source.sourcesContent[0].split("\n")[at.originalLine].slice(Math.max(0, at.originalColumn - 100), at.originalColumn + 200)}\n`,
);
