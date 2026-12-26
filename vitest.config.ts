import { cloudflareTest, readD1Migrations } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig({
	plugins: [cloudflareTest({ config: true })],
	test: {
		include: ["tests/worker/**/*.test.ts"],
		provide: { reports: await readD1Migrations("migrations/reports"), backups: await readD1Migrations("migrations/backups") },
	},
});
