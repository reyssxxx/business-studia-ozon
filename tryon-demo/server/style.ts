// Определение стиля одежды по фото покупателя: «в чём он пришёл».
//   POST /api/style → { image: data URI } → { ok, styles, items, palette, model }
// Фото не сохраняется. Используем бесплатные модели с поддержкой картинок через Pollinations,
// первая основная, вторая запасная. Ответ нормализуем: доли стилей в сумме дают 1.
import { withKeys } from "./keys.js";
import type { Env } from "./providers/types.js";

export type StyleKey = "formal" | "smart" | "minimal" | "preppy" | "casual" | "street" | "sport" | "outdoor" | "romantic";
const KEYS: StyleKey[] = ["formal", "smart", "minimal", "preppy", "casual", "street", "sport", "outdoor", "romantic"];

export interface StyleResponse {
  ok: boolean;
  styles?: Record<StyleKey, number>;
  items?: string[];
  palette?: "neutral" | "earth" | "bright";
  model?: string;
  ms?: number;
  error?: string;
}

// Основной: Gemini Flash Lite через OpenRouter (около $0,0005 за фото). Запасные: бесплатные модели Pollinations.
const SOURCES: { pool: "openrouter" | "pollinations"; model: string; url: string }[] = [
  { pool: "openrouter", model: "google/gemini-3.1-flash-lite", url: "https://openrouter.ai/api/v1/chat/completions" },
  { pool: "pollinations", model: "openai/gpt-5.4-nano", url: "https://gen.pollinations.ai/v1/chat/completions" },
  { pool: "pollinations", model: "openai/gpt-6.1-terra", url: "https://gen.pollinations.ai/v1/chat/completions" },
];
const DATA_URI = /^data:image\/(jpeg|png|webp);base64,/;
const MAX_CHARS = 2_500_000;

const PROMPT = `Look only at the clothing the person is actually wearing and visible in the photo. Reply with JSON only:
{"visible":true|false,"styles":{"formal":0-1,"smart":0-1,"minimal":0-1,"preppy":0-1,"casual":0-1,"street":0-1,"sport":0-1,"outdoor":0-1,"romantic":0-1},"items":["short list of visible garments with colors"],"palette":"neutral|earth|bright"}
"visible" is false when the clothing can barely be seen (close-up face, heavy cropping, coat hiding everything, bare torso). Then set all styles to 0.
The styles values must sum to 1. Use two or three styles when the outfit mixes them; do not spread values evenly just to be safe.
formal = suit, tailored jacket, dress shirt with dress trousers, oxfords, pumps, sheath dress.
smart = chinos, oxford shirt, knitwear with trousers, loafers, blazer with jeans, shirt dress.
minimal = plain monochrome pieces in black, white, grey, beige; clean cuts, no prints or logos, simple sneakers.
preppy = collegiate look: button-down shirt, crewneck sweater, pleated skirt, chinos, loafers, plaid, stripes.
casual = jeans, t-shirt, plain sweatshirt, sneakers, everyday relaxed basics.
street = oversized hoodie, graphic prints, cargo pants, bomber, baggy fit, chunky sneakers, cap.
sport = athletic wear, leggings, joggers, sports top, running shoes, tracksuit.
outdoor = technical jackets, windbreaker, fleece, hiking boots, cargo, functional layers, backpack.
romantic = soft feminine look: blouse, flowy or floral dress, pleated midi skirt, delicate details.`;

function json(body: StyleResponse, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function normalize(raw: unknown): Record<StyleKey, number> | null {
  const o = (raw && typeof raw === "object" ? (raw as { styles?: Record<string, unknown> }).styles : null) ?? null;
  if (!o) return null;
  const vals = KEYS.map((k) => Math.max(0, Number(o[k]) || 0));
  const sum = vals.reduce((a, b) => a + b, 0);
  if (sum <= 0) return null;
  return Object.fromEntries(KEYS.map((k, i) => [k, vals[i] / sum])) as Record<StyleKey, number>;
}

async function ask(model: string, url: string, image: string, key: string): Promise<StyleResponse> {
  const r = await fetch(url, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "content-type": "application/json" },
    body: JSON.stringify({
      model,
      messages: [{ role: "user", content: [{ type: "text", text: PROMPT }, { type: "image_url", image_url: { url: image } }] }],
      response_format: { type: "json_object" },
    }),
    signal: AbortSignal.timeout(25_000),
  });
  if (!r.ok) throw new Error(`${model}: ${r.status}`);
  const content = ((await r.json()) as { choices?: { message?: { content?: string } }[] }).choices?.[0]?.message?.content ?? "";
  const parsed = JSON.parse(content.replace(/^```json|```$/g, "").trim());
  // одежды не видно или все доли почти равны: лучше без данных, чем выдумывать стиль
  if (parsed.visible === false) throw new Error(`${model}: одежда на фото не видна`);
  const styles = normalize(parsed);
  if (!styles) throw new Error(`${model}: пустые доли стилей`);
  if (Math.max(...KEYS.map((k) => styles[k])) < 0.22) throw new Error(`${model}: стиль не определился`);
  const palette = ["neutral", "earth", "bright"].includes(parsed.palette) ? parsed.palette : "neutral";
  const items = Array.isArray(parsed.items) ? parsed.items.slice(0, 6).map((x: unknown) => String(x).slice(0, 60)) : [];
  return { ok: true, styles, items, palette, model };
}

export async function handleStyle(req: Request, env: Env): Promise<Response> {
  if (req.method !== "POST") return json({ ok: false, error: "method" }, 405);

  const raw = await req.text();
  if (raw.length > MAX_CHARS) return json({ ok: false, error: "Фото слишком большое" }, 413);
  let image = "";
  try {
    image = JSON.parse(raw).image;
  } catch {
    return json({ ok: false, error: "bad json" }, 400);
  }
  if (typeof image !== "string" || !DATA_URI.test(image)) return json({ ok: false, error: "Неверный формат изображения" }, 400);

  const started = Date.now();
  let last = "";
  for (const { pool, model, url } of SOURCES) {
    try {
      const res = await withKeys(pool, env, (key) => ask(model, url, image, key!), { strategy: "ordered" });
      return json({ ...res, ms: Date.now() - started });
    } catch (e) {
      last = (e as Error).message;
      console.warn("[style]", last);
    }
  }
  return json({ ok: false, error: "Не удалось определить стиль по фото" }, 502);
}
