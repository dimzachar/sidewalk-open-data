import { bindings, defineConfig } from "cf/config";
import * as entrypoint from "./worker/index.ts" with { type: "cf-worker" };

export default defineConfig({
	worker: {
		name: "sidewalk-map",
		compatibilityDate: "2026-12-17",
		entrypoint,
		workersDev: true,
		previewUrls: false, // else every older version stays reachable, with the limits it had and the same databases
		// Only the Worker's requests count towards the 100,000 a day. A file that does not exist would start it too,
		// such as a map square without streets, so these paths are answered without it.
		assets: {
			notFoundHandling: "404-page", // site/404.html answers at a wrong address, without starting the Worker
			runWorkerFirst: [
				"/api/*",
				"/mcp",
				// one map square of the open dataset, which the Worker takes out of a file with several (worker/open-data.ts). An "!" would win over it,
				// so the other folders of the dataset are named one by one. The site itself reads /squares/, which costs no request
				"/data/v1/tiles/16/*/*",
				"!/data/v1/towns/*",
				"!/data/v1/streets/*",
				"!/data/v1/narrowest/*",
				"!/data/v1/features/*",
				"!/squares/*",
				"!/cant-pass/*",
				// the tables of /streets lie several pages in one file (worker/tables.ts). The page of each town is a file
				"/streets/en/*/*",
				"/streets/el/*/*",
				"!/tables/*",
				"!/el/*",
				"!/vendor/*",
				"!/features/*",
				"!/pictures/*",
				"!/embed/*",
				"!/homes/*",
				"!/duel/*",
				"!/school/*",
				"!/hospital/*",
				"!/stop/*",
				"!/worst/*",
				"!/ask/*",
				"!/kept/*",
				"!/v/*",
				"!/icons/*",
				"!/favicon.ico",
				"!/robots.txt",
				"!/.*",
				"!/wp-*",
				"!/*.php",
			],
		},
		observability: {
			enabled: true,
			// Only our own messages, such as an error. The log of each request would keep the visitor's address for days, and a trace
			// their town and browser. The page /privacy says that neither is kept.
			logs: { enabled: true, invocationLogs: false },
			traces: { enabled: false },
			redactQueryString: true,
		},
		env: {
			VERSION: bindings.text("dev"), // scripts/deploy.sh fills in the commit
			// scripts/deploy.sh creates both databases and fills in their ids
			REPORTS: bindings.d1({ name: "sidewalk-reports" }),
			BACKUPS: bindings.d1({ name: "sidewalk-backups" }),
			ASSETS: bindings.assets(), // the published files, for worker/open-data.ts
			ASKS: bindings.rateLimit({ namespace: "4102", simple: { limit: 120, period: 60 } }), // questions to the MCP server and to /api/v1/
			WRITES: bindings.rateLimit({ namespace: "4101", simple: { limit: 10, period: 60 } }), // messages of one visitor
			ALL_WRITES: bindings.rateLimit({ namespace: "4103", simple: { limit: 30, period: 60 } }), // messages of all visitors together
			STATUS: bindings.rateLimit({ namespace: "4104", simple: { limit: 30, period: 60 } }), // health and the nightly jobs
		},
	},
});
