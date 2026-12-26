import { bindings, defineConfig } from "cf/config";
import * as entrypoint from "./worker/index.ts" with { type: "cf-worker" };

export default defineConfig({
	worker: {
		name: "sidewalk-map",
		compatibilityDate: "2026-12-17",
		entrypoint,
		workersDev: true,
		observability: {
			enabled: true,
			logs: { enabled: true },
			traces: { enabled: true, headSamplingRate: 0.05 },
		},
		env: {
			VERSION: bindings.text("dev"), // scripts/deploy.sh fills in the commit
			// scripts/deploy.sh creates both databases and fills in their ids
			REPORTS: bindings.d1({ name: "sidewalk-reports" }),
			BACKUPS: bindings.d1({ name: "sidewalk-backups" }),
			ASSETS: bindings.assets(), // the published files, for worker/open-data.ts
			ASKS: bindings.rateLimit({ namespace: "4102", simple: { limit: 120, period: 60 } }), // questions to the MCP server
			WRITES: bindings.rateLimit({ namespace: "4101", simple: { limit: 10, period: 60 } }),
		},
	},
});
