// Определение стиля по фото-аватарам: печатает доли и главный стиль. Нужен POLLINATIONS_KEY в .env.
// Запуск: node scripts/test-style.mjs [файлы...]
import { createServer, loadEnv } from "vite";
import { readFileSync, readdirSync } from "node:fs";

const env = loadEnv("development", process.cwd(), "");
const vite = await createServer({ server: { middlewareMode: true }, appType: "custom", logLevel: "error" });
const { handleStyle } = await vite.ssrLoadModule("/server/style.ts");
const dir = "src/assets/avatars/";
const files = process.argv.slice(2).length ? process.argv.slice(2) : readdirSync(dir).filter((f) => /\.(jpg|webp)$/.test(f)).map((f) => dir + f);
for (const f of files) {
  const mime = f.endsWith(".webp") ? "image/webp" : "image/jpeg";
  const image = `data:${mime};base64,` + readFileSync(f).toString("base64");
  const r = await handleStyle(new Request("http://x/api/style", { method: "POST", body: JSON.stringify({ image }) }), env);
  const d = await r.json();
  if (!d.ok) { console.log(f, "→", r.status, d.error); continue; }
  const top = Object.entries(d.styles).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k, v]) => `${k} ${Math.round(v * 100)}%`).join(", ");
  console.log(f.replace(dir, ""), "→", top, "|", (d.items ?? []).join("; "), `(${d.model}, ${d.ms} мс)`);
}
await vite.close();
