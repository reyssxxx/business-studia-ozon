// Карточка для соцсетей: фото примерки, название вещи или образа, цена и пометка «создано нейросетью».
// Рисуется на canvas в браузере, фото никуда не отправляется.
import logoUrl from "../assets/ozon.svg?url";

export interface CardItem {
  title: string;
  image: string;
}
export interface CardInput {
  /** фото примерки (data URI или адрес) */
  photo: string;
  title: string;
  /** подпись над названием */
  kicker: string;
  /** цена к оплате, ₽ */
  price?: number;
  /** вещи образа: показываем миниатюры */
  items?: CardItem[];
}

export const CARD_W = 1080;
export const CARD_H = 1350;
const FONT = '"Onest", "Inter", system-ui, -apple-system, sans-serif';

async function loadImage(src: string): Promise<ImageBitmap | HTMLImageElement> {
  try {
    const blob = await (await fetch(src)).blob();
    return await createImageBitmap(blob);
  } catch {
    return await new Promise((res, rej) => {
      const i = new Image();
      i.onload = () => res(i);
      i.onerror = () => rej(new Error("image"));
      i.src = src;
    });
  }
}

function rounded(c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  c.beginPath();
  c.roundRect(x, y, w, h, r);
}

/** картинка «cover» в прямоугольник, привязка к верху (лицо не обрезаем) */
function cover(c: CanvasRenderingContext2D, img: ImageBitmap | HTMLImageElement, x: number, y: number, w: number, h: number, r: number, topBias = 0.15) {
  const iw = "naturalWidth" in img ? img.naturalWidth : img.width;
  const ih = "naturalHeight" in img ? img.naturalHeight : img.height;
  const k = Math.max(w / iw, h / ih);
  const dw = iw * k;
  const dh = ih * k;
  c.save();
  rounded(c, x, y, w, h, r);
  c.clip();
  c.drawImage(img, x + (w - dw) / 2, y - (dh - h) * topBias, dw, dh);
  c.restore();
}

function fit(c: CanvasRenderingContext2D, text: string, maxW: number): string {
  if (c.measureText(text).width <= maxW) return text;
  let t = text;
  while (t.length > 1 && c.measureText(t + "…").width > maxW) t = t.slice(0, -1);
  return t.trimEnd() + "…";
}

const BLUE = "#005bff";
const PINK = "#f91155";

/** логотип Ozon белым: исходный svg синий, перекрашиваем через маску */
function whiteLogo(img: ImageBitmap | HTMLImageElement, h: number): HTMLCanvasElement {
  const iw = "naturalWidth" in img ? img.naturalWidth : img.width;
  const ih = "naturalHeight" in img ? img.naturalHeight : img.height;
  const k = document.createElement("canvas");
  k.width = Math.round((iw / ih) * h);
  k.height = h;
  const g = k.getContext("2d")!;
  g.drawImage(img, 0, 0, k.width, k.height);
  g.globalCompositeOperation = "source-in";
  g.fillStyle = "#fff";
  g.fillRect(0, 0, k.width, k.height);
  return k;
}

/** Карточка в духе Ozon: сплошной синий, жёсткие края, розовая подложка под фото, ценник-наклейка. */
export async function makeShareCard(input: CardInput): Promise<Blob> {
  await Promise.all(["500 30px", "700 30px", "800 30px"].map((f) => document.fonts?.load(`${f} Onest`).catch(() => undefined)));
  const canvas = document.createElement("canvas");
  canvas.width = CARD_W;
  canvas.height = CARD_H;
  const c = canvas.getContext("2d")!;

  const [photo, logo, thumbs] = await Promise.all([
    loadImage(input.photo),
    loadImage(logoUrl).catch(() => null),
    Promise.all((input.items ?? []).slice(0, 4).map((x) => loadImage(x.image).catch(() => null))),
  ]);
  const hasItems = thumbs.some(Boolean);

  c.fillStyle = BLUE;
  c.fillRect(0, 0, CARD_W, CARD_H);

  // кольцо из логотипа, уходит за край
  c.strokeStyle = "rgba(255,255,255,0.13)";
  c.lineWidth = 70;
  c.beginPath();
  c.arc(CARD_W - 40, 250, 230, 0, Math.PI * 2);
  c.stroke();
  c.beginPath();
  c.arc(-30, CARD_H - 150, 170, 0, Math.PI * 2);
  c.stroke();

  // шапка
  if (logo) {
    const wl = whiteLogo(logo, 88);
    c.drawImage(wl, 64, 56, wl.width / 2, 44);
  }
  c.textBaseline = "alphabetic";
  c.fillStyle = "#fff";
  c.font = `800 30px ${FONT}`;
  c.textAlign = "right";
  c.fillText("ВИРТУАЛЬНАЯ ПРИМЕРКА", CARD_W - 64, 92);
  c.textAlign = "left";

  // фото целиком, без обрезки: человек в полный рост. Рамка подгоняется под пропорции снимка
  const iw = "naturalWidth" in photo ? photo.naturalWidth : photo.width;
  const ih = "naturalHeight" in photo ? photo.naturalHeight : photo.height;
  const frame = 14;
  const px = 64;
  const py = 150;
  const k = Math.min((620 - frame * 2) / iw, ((hasItems ? 830 : 900) - frame * 2) / ih);
  const pw = Math.round(iw * k) + frame * 2;
  const ph = Math.round(ih * k) + frame * 2;
  c.fillStyle = PINK;
  c.fillRect(px + 36, py + 36, pw, ph);
  c.save();
  c.shadowColor = "rgba(0,0,40,0.25)";
  c.shadowBlur = 30;
  c.fillStyle = "#fff";
  c.fillRect(px, py, pw, ph);
  c.restore();
  c.drawImage(photo, px + frame, py + frame, pw - frame * 2, ph - frame * 2);

  // лента про нейросеть
  c.font = `800 22px ${FONT}`;
  const tag = "ФОТО СОЗДАНО НЕЙРОСЕТЬЮ";
  const tw = c.measureText(tag).width + 36;
  c.fillStyle = "#001a34";
  c.fillRect(px + frame, py + ph - frame - 52, Math.min(tw, pw - frame * 2), 52);
  c.fillStyle = "#fff";
  c.textBaseline = "middle";
  c.fillText(tag, px + frame + 18, py + ph - frame - 25, pw - frame * 2 - 36);
  c.textBaseline = "alphabetic";

  // справа от фото на пустом месте: цена обычным текстом и вещи образа
  const sx = px + pw + 36 + 44;
  const sw = CARD_W - 64 - sx;
  let sy = py + 70;
  if (input.price) {
    const label = input.price.toLocaleString("ru-RU") + " ₽";
    c.fillStyle = "#a8c8ff";
    c.font = `800 22px ${FONT}`;
    c.letterSpacing = "2px";
    c.fillText("ЦЕНА ПО КАРТЕ", sx, sy);
    c.letterSpacing = "0px";
    let pf = 72;
    c.font = `800 ${pf}px ${FONT}`;
    while (pf > 36 && c.measureText(label).width > sw) c.font = `800 ${(pf -= 2)}px ${FONT}`;
    c.fillStyle = "#fff";
    c.fillText(label, sx, sy + pf + 6);
    sy += pf + 6 + 56;
  }
  if (hasItems) {
    const gap = 14;
    const size = Math.min(120, Math.floor((sw - gap) / 2));
    thumbs.forEach((t, i) => {
      if (!t) return;
      const x = sx + (i % 2) * (size + gap);
      const y2 = sy + Math.floor(i / 2) * (size + gap);
      c.fillStyle = "#fff";
      c.fillRect(x, y2, size, size);
      c.save();
      c.beginPath();
      c.rect(x + 6, y2 + 6, size - 12, size - 12);
      c.clip();
      cover(c, t, x + 6, y2 + 6, size - 12, size - 12, 0, 0.3);
      c.restore();
    });
  }

  // подпись под фото
  const y = py + ph + 36 + 56 + 44;
  c.fillStyle = "#a8c8ff";
  c.font = `800 26px ${FONT}`;
  c.letterSpacing = "3px";
  c.fillText(input.kicker.toUpperCase(), 64, y - 62);
  c.letterSpacing = "0px";
  c.fillStyle = "#fff";
  let fs = 64;
  c.font = `800 ${fs}px ${FONT}`;
  while (fs > 40 && c.measureText(input.title).width > CARD_W - 128) c.font = `800 ${(fs -= 2)}px ${FONT}`;
  c.fillText(fit(c, input.title, CARD_W - 128), 64, y);

  c.fillStyle = "rgba(255,255,255,0.78)";
  c.font = `500 22px ${FONT}`;
  c.fillText("Фото обработано нейросетью, посадка может отличаться от реальной", 64, CARD_H - 36);

  return await new Promise((res, rej) => canvas.toBlob((b) => (b ? res(b) : rej(new Error("toBlob"))), "image/jpeg", 0.92));
}
