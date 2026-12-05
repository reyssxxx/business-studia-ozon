// Проверка стилиста на всём каталоге: жёсткие правила, режим «Что-то новое», разнообразие стилей.
// Запуск: node scripts/test-stylist.mjs
import { createServer } from "vite";

const vite = await createServer({ server: { middlewareMode: true }, appType: "custom", logLevel: "error" });
const { ITEMS } = await vite.ssrLoadModule("/src/data/catalog.ts");
const { buildLooks, currentSeason, compatible } = await vite.ssrLoadModule("/src/lib/stylist.ts");
const { buildProfile, STYLES, closeness } = await vite.ssrLoadModule("/src/lib/profile.ts");
const { PERSONAS } = await vite.ssrLoadModule("/src/data/personas.ts");

// доли по всем стилям, как их возвращает сервер
const shares = (o) => Object.fromEntries(STYLES.map((k) => [k, o[k] ?? 0]));
const photos = { none: null, street: { styles: shares({ street: 0.6, casual: 0.3, sport: 0.1 }), items: [], palette: "neutral" }, formal: { styles: shares({ formal: 0.6, smart: 0.4 }), items: [], palette: "neutral" } };
let bad = 0, calls = 0;
const fail = (m) => { bad++; if (bad <= 15) console.log("  ✗", m); };
const newStyles = new Map();
const cover = { m: { forYou: 0, newL: 0, total: 0 }, f: { forYou: 0, newL: 0, total: 0 } };

for (const gender of ["m", "f"]) {
  for (const persona of PERSONAS) for (const [pk, photo] of Object.entries(photos)) {
    const profile = buildProfile({ photo, wardrobe: persona.wardrobe, events: [] });
    const owned = new Set(persona.wardrobe.map((w) => w.id));
    for (const main of ITEMS) {
      if (main.gender && main.gender !== gender) continue;
      if (!main.tryOn) continue;
      const base = { gender, owned, now: currentSeason(), profile };
      const fy = buildLooks(main.id, { ...base, mode: "for-you" });
      const nw = buildLooks(main.id, { ...base, mode: "new" });
      cover[gender].total++;
      if (fy.length) cover[gender].forYou++;
      if (nw.length) cover[gender].newL++;
      for (const [mode, looks] of [["for-you", fy], ["new", nw]]) for (const l of looks) {
        calls++;
        const its = l.items.map((x) => x.item);
        const tag = `${gender}/${persona.id}/${pk}/${mode}/${main.id}/${l.style}`;
        if (!compatible(its, base)) fail(`жёсткие правила нарушены: ${tag}`);
        if (/[а-я]/i.test(l.title) && !/^Образ \d$/.test(l.title)) fail(`название образа не «Образ N»: ${l.title}`);
        if (l.reasons.some((r) => /стиль|деловой|уличный|спортивный|минимализм|преппи|романтичный|аутдор|смарт/i.test(r))) fail(`в причинах есть название стиля: ${l.reasons.join(" | ")}`);
        if (mode === "new" && profile) {
          const top2 = [...STYLES].sort((a, b) => profile.styles[b] - profile.styles[a]).slice(0, 2);
          if (top2.includes(l.style) && main.styles.some((s) => !top2.includes(s))) fail(`новое в привычном стиле: ${tag}`);
          newStyles.set(l.style, (newStyles.get(l.style) ?? 0) + 1);
        }
      }
    }
  }
}
// Шкала «градус образа»: правила на всех уровнях, удалённость от привычного растёт
const LEVELS = [1, 25, 50, 75, 100];
const dist = [];
for (const bold of LEVELS) {
  let sum = 0, n = 0, accents = 0, count = 0, mixes = 0;
  for (const gender of ["m", "f"]) for (const persona of PERSONAS) for (const photo of Object.values(photos)) {
    const profile = buildProfile({ photo, wardrobe: persona.wardrobe, events: [] });
    const base = { gender, owned: new Set(persona.wardrobe.map((w) => w.id)), now: currentSeason(), profile, mode: "new", bold };
    for (const main of ITEMS) {
      if ((main.gender && main.gender !== gender) || !main.tryOn) continue;
      const look = buildLooks(main.id, base)[0];
      if (!look) continue;
      const its = look.items.map((x) => x.item);
      if (!compatible(its, base)) fail(`жёсткие правила нарушены на градусе ${bold}: ${main.id}`);
      for (const it of its.slice(1)) { sum += 1 - closeness(it.styles, profile); n++; }
      if (look.reasons.some((r) => /Смелый микс/.test(r))) mixes++;
      if (its.filter((i) => !i.styles.includes(look.style)).length > 1) fail(`больше одной неожиданной вещи: ${main.id}`);
      accents += its.slice(1).filter((i) => i.tone === "accent").length;
      count++;
    }
  }
  dist.push(sum / n);
  console.log(`градус ${bold}: удалённость ${(sum / n).toFixed(3)}, с ярким акцентом ${Math.round((accents / count) * 100)}%, смелый микс ${Math.round((mixes / count) * 100)}%, образов ${count}`);
}
if (dist.some((d, i) => i && d < dist[i - 1])) fail("удалённость не растёт вместе с градусом");

for (const g of ["m", "f"]) console.log(`фигура ${g}: вещей ${cover[g].total}, «Для вас» дало образ у ${cover[g].forYou}, «Что-то новое» у ${cover[g].newL}`);
console.log("стили в «Что-то новое»:", Object.fromEntries([...newStyles].sort((a, b) => b[1] - a[1])), `(разных: ${newStyles.size})`);
console.log(`проверено образов: ${calls}, нарушений: ${bad}`);
await vite.close();
process.exit(bad || newStyles.size < 5 ? 1 : 0);
