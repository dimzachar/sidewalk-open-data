import { bindings, defineConfig, triggers } from "cf/config";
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
		triggers: [
			triggers.scheduled({ schedule: "17 3 * * *" }), // CHECKS in worker/index.ts
			triggers.scheduled({ schedule: "37 3 * * *" }), // backup
		],
		env: {
			VERSION: bindings.text("dev"), // scripts/deploy.sh fills in the commit
			// scripts/deploy.sh creates both databases and fills in their ids
			REPORTS: bindings.d1({ name: "sidewalk-reports" }),
			BACKUPS: bindings.d1({ name: "sidewalk-backups" }),
			WRITES: bindings.rateLimit({ namespace: "4101", simple: { limit: 10, period: 60 } }),
		},
	},
});
