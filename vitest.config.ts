import { buildPagesASSETSBinding, cloudflareTest, readD1Migrations } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig({
	plugins: [
		cloudflareTest(async () => ({
			config: true,
			// the published files, as `npm run build` left them
			miniflare: { serviceBindings: { ASSETS: await buildPagesASSETSBinding("_site") } },
		})),
	],
	test: {
		include: ["tests/worker/**/*.test.ts"],
		provide: { reports: await readD1Migrations("migrations/reports"), backups: await readD1Migrations("migrations/backups") },
	},
});
