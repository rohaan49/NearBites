import { useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Star } from "lucide-react";
import { useLanguage } from "@/lib/language";

export type CustomerReview = { id?: string; rating: number; comment: string; created_at: string; reviewer_name?: string };

export function ReviewCarousel({ reviews, total, demo = false }: { reviews: CustomerReview[]; total?: number; demo?: boolean }) {
  const { t } = useLanguage();
  const [index, setIndex] = useState(0);
  const startX = useRef<number | null>(null);
  const current = reviews[Math.min(index, reviews.length - 1)];
  const move = (step: number) => setIndex((value) => Math.max(0, Math.min(reviews.length - 1, value + step)));

  return <section className="mt-5 rounded-2xl border border-border bg-card p-4 sm:p-5" aria-label={t("Customer reviews")}>
    <div className="flex items-center justify-between gap-3">
      <h2 className="font-display text-lg font-bold">{t("Customer reviews")} ({total ?? reviews.length})</h2>
      {demo && <span className="text-xs text-muted-foreground">{t("Fictional demo reviews")}</span>}
    </div>
    {!current ? <p className="mt-3 text-sm text-muted-foreground">{t("No reviews yet.")}</p> : <>
      <div className="mt-4 min-h-36 rounded-xl bg-secondary p-4 touch-pan-y focus-visible:outline-2 focus-visible:outline-primary" tabIndex={0}
        onKeyDown={(event) => { if (event.key === "ArrowLeft") move(1); if (event.key === "ArrowRight") move(-1); }}
        onTouchStart={(event) => { startX.current = event.changedTouches[0]?.screenX ?? null; }}
        onTouchEnd={(event) => { const end = event.changedTouches[0]?.screenX; if (startX.current !== null && end !== undefined && Math.abs(end - startX.current) > 50) move(end < startX.current ? 1 : -1); startX.current = null; }}>
        <div className="flex flex-wrap items-center gap-2">
          <strong>{current.reviewer_name || t("Customer")}</strong>
          <span className="inline-flex items-center gap-1 rounded-full bg-card px-2 py-0.5 text-sm font-semibold" aria-label={`${current.rating} ${t("out of 5 stars")}`}><Star size={14} className="fill-amber-500 text-amber-500" aria-hidden="true" />{current.rating}/5</span>
        </div>
        <p className="mt-3 whitespace-pre-wrap break-words text-sm">{current.comment || t("No written comment")}</p>
        <p className="mt-3 text-xs text-muted-foreground">{new Date(current.created_at).toLocaleDateString()}</p>
      </div>
      <div className="mt-3 flex items-center justify-between gap-3">
        <button type="button" onClick={() => move(-1)} disabled={index === 0} aria-label={t("Previous review")} className="rounded-full border border-border p-2 disabled:opacity-40"><ChevronLeft size={20} /></button>
        <span className="text-xs text-muted-foreground" aria-live="polite">{index + 1} / {reviews.length}</span>
        <button type="button" onClick={() => move(1)} disabled={index >= reviews.length - 1} aria-label={t("Next review")} className="rounded-full border border-border p-2 disabled:opacity-40"><ChevronRight size={20} /></button>
      </div>
    </>}
  </section>;
}
