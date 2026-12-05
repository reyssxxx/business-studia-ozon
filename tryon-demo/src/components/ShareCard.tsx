// «Поделиться»: собираем красивую карточку для соцсетей, показываем превью и отправляем или сохраняем.
import { useEffect, useState } from "react";
import { Button, Sheet, Sparkle } from "./ui";
import { makeShareCard, type CardInput } from "../lib/shareCard";
import { track } from "../lib/analytics";
import { useStore } from "../store";

export default function ShareCard({ card, itemId, onClose }: { card: CardInput; itemId: string; onClose: () => void }) {
  const { showToast } = useStore();
  const [blob, setBlob] = useState<Blob | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true;
    let made: string | null = null;
    makeShareCard(card)
      .then((b) => {
        if (!alive) return;
        made = URL.createObjectURL(b);
        setBlob(b);
        setUrl(made);
      })
      .catch(() => alive && setFailed(true));
    return () => {
      alive = false;
      if (made) URL.revokeObjectURL(made);
    };
    // карточка собирается один раз при открытии
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const file = blob ? new File([blob], "primerka-ozon.jpg", { type: "image/jpeg" }) : null;
  const canShare = !!file && !!navigator.canShare?.({ files: [file] });

  const save = () => {
    if (!url) return;
    const a = document.createElement("a");
    a.href = url;
    a.download = "primerka-ozon.jpg";
    a.click();
    track({ type: "share", item: itemId });
    showToast("Карточка сохранена, можно выложить в соцсети");
  };
  const share = async () => {
    if (!file) return;
    track({ type: "share", item: itemId });
    try {
      await navigator.share({ files: [file], title: card.title, text: "Как тебе? Примерка на Ozon" });
    } catch {
      /* покупатель закрыл меню «Поделиться» */
    }
  };

  return (
    <Sheet title="Карточка для соцсетей" onClose={onClose}>
      <div className="px-4 pb-2">
        <div className="mx-auto aspect-[4/5] w-full max-w-[340px] overflow-hidden rounded-2xl bg-bg2 shadow-sm">
          {url ? <img src={url} alt="Карточка с примеркой" className="fade h-full w-full object-cover" /> : failed ? <div className="grid h-full place-items-center p-6 text-center text-[14px] text-mute">Не получилось собрать карточку</div> : <div className="grid h-full place-items-center"><span className="h-6 w-6 animate-spin rounded-full border-2 border-ai/30 border-t-ai" /></div>}
        </div>
        <div className="mt-3 grid gap-2">
          {canShare ? (
            <Button variant="ai" onClick={share}>
              <Sparkle size={15} /> Поделиться
            </Button>
          ) : null}
          <Button variant={canShare ? "white" : "ai"} onClick={save} disabled={!url}>
            Сохранить картинку
          </Button>
        </div>
        <p className="mt-2 text-center text-[12px] text-mute">Картинка собрана на вашем устройстве. На ней отмечено, что фото создано нейросетью.</p>
      </div>
    </Sheet>
  );
}
