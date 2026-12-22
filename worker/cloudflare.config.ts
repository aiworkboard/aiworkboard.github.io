import { bindings, defineConfig, triggers } from "cf/config";

export default defineConfig({
	worker: {
		name: "aiworkboard-bob",
		compatibilityDate: "2026-12-22",
		entrypoint: "src/index.js",
		workersDev: true,
		triggers: [
			triggers.scheduled({ schedule: "30 * * * *" }),
		],
		env: {
			NEBIUS_BASE_URL: bindings.text("https://api.tokenfactory.eu-south1.nebius.com/v1"),
			ALLOWED_MODELS: bindings.text("deepseek-ai/DeepSeek-V4.1-Flash-1017-fast"),
			ALLOWED_ORIGINS: bindings.text("https://aiworkboard.github.io,https://isgudtek.github.io,http://127.0.0.1:4321,http://localhost:4321,http://127.0.0.1:8080,http://localhost:8080"),
			MAX_BODY_BYTES: bindings.text("200000"),
			MAX_OUTPUT_TOKENS: bindings.text("1400"),
			RATE_LIMIT_PER_MINUTE: bindings.text("20"),
			GITHUB_REPO: bindings.text("aiworkboard/aiworkboard.github.io"),
			GITHUB_WORKFLOW: bindings.text("sync-and-deploy.yml"),
		},
	},
});
