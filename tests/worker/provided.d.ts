import type { D1Migration } from "cloudflare:test";

declare module "vitest" {
	interface ProvidedContext {
		reports: Array<D1Migration>;
		backups: Array<D1Migration>;
	}
}
