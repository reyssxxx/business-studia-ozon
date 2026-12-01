// Генерация фото-моделей для режима «по росту и весу» через Gemini (OpenRouter).
// Запуск: node scripts/gen-avatars.mjs [id ...]   (например: node scripts/gen-avatars.mjs m-3 f-4b)
// Ключ OPENROUTER_KEY(S) берётся из .env. Одна картинка стоит около $0,04–0,05.
// Модели получаются разные: возраст, волосы, тон кожи и телосложение (5 ступеней ИМТ). Фон и одежда одинаковые,
// чтобы примерка работала одинаково на всех.
import { writeFileSync, existsSync, mkdirSync } from "node:fs";
try { process.loadEnvFile(".env"); } catch {}

const KEY = (process.env.OPENROUTER_KEYS || process.env.OPENROUTER_KEY || "").split(",")[0].trim();
const MODEL = process.env.AVATAR_MODEL || "google/gemini-nano-banana-2.1";
if (!KEY) throw new Error("нет OPENROUTER_KEY в .env");

const SCENE =
  "Photorealistic full-body studio photograph, the whole person visible from head to shoes with a little space above and below, standing straight and facing the camera, " +
  "arms relaxed a little away from the body, neutral calm expression, natural skin texture, realistic proportions. " +
  "Wearing a plain fitted white crew-neck t-shirt, plain light grey straight trousers and white minimalist sneakers. " +
  "Plain light grey seamless studio background, soft even lighting, sharp focus, no text, no logo, no props.";

// Ступени телосложения: ИМТ ~ <19,5 / 19,5–22 / 22–25,5 / 25,5–29 / от 29
const MEN = [
  "a 24 year old very lean slender man, narrow shoulders, short dark brown hair, light olive skin",
  "a 29 year old slim man with a light build, short light brown hair, fair skin, light stubble",
  "a 31 year old man with an average athletic build, broad shoulders, short black hair, medium brown skin",
  "a 35 year old sturdy stocky man with a soft round belly and wide frame, short hair, beard, fair skin",
  "a 40 year old tall plus-size heavy man with a large belly and wide hips, short grey-brown hair, tan skin",
];
const WOMEN = [
  "a 23 year old very slim slender woman with narrow hips, long straight dark hair worn loose, light skin",
  "a 28 year old slim woman with a light build, shoulder-length wavy light brown hair, fair skin",
  "a 30 year old woman with an average toned build and defined waist, dark hair in a ponytail, medium brown skin",
  "a 34 year old curvy woman with full hips and thighs and a soft belly, shoulder-length auburn hair, fair skin",
  "a 38 year old plus-size woman with a full figure, wide hips and soft arms, short dark curly hair, tan skin",
];

// Второй типаж на каждой ступени (id с суффиксом b): другое лицо, возраст и причёска
const MEN_B = [
  "a 27 year old very lean slender man, narrow shoulders, medium-length wavy blond hair, fair skin with freckles",
  "a 33 year old slim man with a light build, short curly dark hair, light beard, light brown skin",
  "a 26 year old man with an average athletic build, short dark hair, East Asian features, clean shaven",
  "a 29 year old sturdy stocky man with a soft round belly and wide frame, short black curly hair, dark brown skin",
  "a 45 year old tall plus-size heavy man with a large belly, bald head, short grey beard, fair skin",
];
const WOMEN_B = [
  "a 31 year old very slim slender woman with narrow hips, short blonde bob haircut, fair skin",
  "a 25 year old slim woman with a light build, long straight red-brown hair, olive skin",
  "a 36 year old woman with an average toned build and defined waist, long wavy black hair, light brown skin",
  "a 27 year old curvy woman with full hips and thighs and a soft belly, long dark brown hair in a loose braid, olive skin",
  "a 42 year old plus-size woman with a full figure, wide hips and soft arms, shoulder-length straight blonde hair, fair skin",
];

const JOBS = {};
MEN.forEach((d, i) => (JOBS[`m-${i}`] = `${d}. ${SCENE}`));
WOMEN.forEach((d, i) => (JOBS[`f-${i}`] = `${d}. ${SCENE}`));
MEN_B.forEach((d, i) => (JOBS[`m-${i}b`] = `${d}. ${SCENE}`));
WOMEN_B.forEach((d, i) => (JOBS[`f-${i}b`] = `${d}. ${SCENE}`));

const only = process.argv.slice(2);
const OUT = process.env.AVATAR_OUT || "avatars-new"; // исходные PNG; в src/assets кладём jpg
mkdirSync("src/assets/avatars", { recursive: true });

async function gen(prompt) {
  const r = await fetch("https://openrouter.ai/api/v1/chat/completions", {
    method: "POST",
    headers: { Authorization: `Bearer ${KEY}`, "content-type": "application/json" },
    body: JSON.stringify({
      model: MODEL,
      modalities: ["image", "text"],
      image_config: { aspect_ratio: "3:4" },
      usage: { include: true },
      messages: [{ role: "user", content: prompt }],
    }),
    signal: AbortSignal.timeout(120_000),
  });
  if (!r.ok) throw new Error(`${r.status}: ${(await r.text()).slice(0, 200)}`);
  const j = await r.json();
  const url = j.choices?.[0]?.message?.images?.[0]?.image_url?.url;
  if (!url) throw new Error("пустой ответ: " + String(j.choices?.[0]?.message?.content ?? "").slice(0, 160));
  const buf = url.startsWith("data:") ? Buffer.from(url.split(",")[1], "base64") : Buffer.from(await (await fetch(url)).arrayBuffer());
  return { buf, cost: j.usage?.cost ?? 0 };
}

let total = 0;
for (const [id, prompt] of Object.entries(JOBS)) {
  if (only.length && !only.includes(id)) continue;
  // новые файлы пишем рядом, под суффиксом .new.png: подключаем после просмотра
  const out = `${OUT}/${id}.png`;
  mkdirSync(OUT, { recursive: true });
  if (existsSync(out) && !only.includes(id)) {
    console.log("skip", id);
    continue;
  }
  try {
    const t0 = Date.now();
    const { buf, cost } = await gen(prompt);
    writeFileSync(out, buf);
    total += cost;
    console.log("ok", out, ((Date.now() - t0) / 1000).toFixed(0) + "s", "$" + cost.toFixed(3));
  } catch (e) {
    console.log("ERR", id, e.message);
  }
}
console.log("итого $" + total.toFixed(3));
