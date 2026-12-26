import workersLint from "@cloudflare/oxlint-config/vite-plus";
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite-plus";

export default defineConfig({
	publicDir: "_site", // made by scripts/build_site.py
	plugins: [cloudflare()],
	fmt: { useTabs: true, printWidth: 140, ignorePatterns: ["data/**", "site/**", "_site/**", "*.md", "*.json", ".github/**"] },
	lint: {
		extends: [workersLint],
		env: workersLint.env,
		ignorePatterns: [...(workersLint.ignorePatterns ?? []), "site/**", "_site/**"],
		options: { typeAware: true, typeCheck: true },
		overrides: [
			{ files: ["cloudflare.config.ts"], rules: { "import/no-namespace": "off" } },
			{ files: ["worker/**"], rules: { "no-console": ["error", { allow: ["log", "warn", "error"] }] } },
		],
	},
});
