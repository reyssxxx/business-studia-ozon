// Платный режим: токен от /api/unlock хранится в браузере. Сервер проверяет подпись сам, кнопка ничего не решает.
import { useSyncExternalStore } from "react";
import { load, save } from "./storage";

interface PaidState {
  token: string | null;
  expiresAt: number;
  /** включён ли платный режим переключателем */
  on: boolean;
  /** доступ истёк: форма пароля подсказывает ввести его снова */
  expired?: boolean;
}

const KEY = "tryon.paid.v1";
let state: PaidState = load<PaidState>(KEY, { token: null, expiresAt: 0, on: false });
const subs = new Set<() => void>();
let timer: ReturnType<typeof setTimeout> | undefined;
/** Доступ закончился: сбрасываем токен сразу в момент истечения, а не при следующем запросе */
function arm() {
  clearTimeout(timer);
  if (state.token && state.expiresAt > Date.now()) timer = setTimeout(() => set({ token: null, expiresAt: 0, on: false, expired: true }), Math.min(state.expiresAt - Date.now() + 500, 2_000_000_000));
}
function set(next: PaidState) {
  state = next;
  save(KEY, next);
  arm();
  subs.forEach((f) => f());
}

// Открытый режим (PAID_FOR_ALL на сервере): платная генерация у всех, пароль не нужен
let open = false;
fetch("/api/tryon")
  .then((r) => r.json())
  .then((d: { paid?: { open?: boolean } }) => {
    if (!!d.paid?.open !== open) {
      open = !!d.paid?.open;
      subs.forEach((f) => f());
    }
  })
  .catch(() => {});
export const paidOpen = () => open;

const valid = (s: PaidState) => !!s.token && s.expiresAt > Date.now();
// Токен истёк: тихо возвращаемся в бесплатный режим
if (state.token && !valid(state)) state = { token: null, expiresAt: 0, on: false, expired: true };
arm();

export function usePaid(): PaidState & { active: boolean; open: boolean } {
  const s = useSyncExternalStore(
    (f) => {
      subs.add(f);
      return () => subs.delete(f);
    },
    () => state,
  );
  const o = useSyncExternalStore(
    (f) => {
      subs.add(f);
      return () => subs.delete(f);
    },
    () => open,
  );
  return { ...s, open: o, active: o || (valid(s) && s.on) };
}

/** Токен для запроса, если платный режим включён и не истёк */
export function paidToken(): string | null {
  if (valid(state) && state.on) return state.token;
  if (state.token && !valid(state)) set({ token: null, expiresAt: 0, on: false, expired: true });
  return null;
}

export async function unlock(password: string): Promise<{ ok: true } | { ok: false; error: string }> {
  try {
    const r = await fetch("/api/unlock", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ password }) });
    const d = (await r.json().catch(() => ({}))) as { ok?: boolean; token?: string; expiresAt?: number; error?: string };
    if (!r.ok || !d.ok || !d.token) return { ok: false, error: d.error ?? "Неверный пароль" };
    set({ token: d.token, expiresAt: d.expiresAt ?? 0, on: true, expired: false });
    return { ok: true };
  } catch {
    return { ok: false, error: "Нет связи с сервером" };
  }
}

export const setPaidOn = (on: boolean) => valid(state) && set({ ...state, on });
export const lock = () => set({ token: null, expiresAt: 0, on: false });
