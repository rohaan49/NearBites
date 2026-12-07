import { useRef, useState, type FormEvent } from "react";
import { Search } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { api, type Dish } from "@/lib/api";
import { useLanguage } from "@/lib/language";
import { DishCard } from "@/components/DishCard";

type Match = {
  dish: Dish;
  evidence: {
    distance_km: number | null;
    portions_sold_30d: number;
    kitchen_rating: number | null;
    kitchen_review_count: number;
    previously_ordered: boolean;
    is_demo: boolean;
  };
};
type FinderResponse = {
  items: Match[];
  total_matches: number;
  message: "matches" | "no_matches" | "need_location" | "dietary_not_verified";
  filters: { dishes: string[]; max_price_pkr: number | null; area: string | null; surplus_only: boolean; near_me: boolean; future_requested: boolean };
};

const prompts = ["Best biryani under Rs 600", "Daal Chawal under Rs 500", "biryani mere paas", "بریانی 600 روپے"];

export function MealFinder() {
  const { t } = useLanguage();
  const [query, setQuery] = useState("");
  const [area, setArea] = useState("");
  const [result, setResult] = useState<FinderResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const requestSeq = useRef(0);

  const invalidate = () => { requestSeq.current += 1; setResult(null); setError(""); setLoading(false); };

  const search = async (text: string) => {
    if (text.trim().length < 2) return;
    const sequence = ++requestSeq.current;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const params = new URLSearchParams({ q: text.trim() });
      if (area.trim()) params.set("area", area.trim());
      const response = await api.get<FinderResponse>(`/meal-finder?${params}`);
      if (sequence === requestSeq.current) setResult(response);
    } catch (err) {
      if (sequence === requestSeq.current) setError(err instanceof Error ? err.message : "Could not search meals.");
    } finally {
      if (sequence === requestSeq.current) setLoading(false);
    }
  };
  const submit = (event: FormEvent) => { event.preventDefault(); void search(query); };

  return <section className="px-4 pt-5" aria-label={t("Find a meal")}>
    <h2 className="font-display text-xl font-bold">{t("Find a meal")}</h2>
    <p className="mt-1 text-sm text-muted-foreground">{t("Tell us the dish, budget or area. English, Urdu and Roman Urdu food names work.")}</p>
    <form onSubmit={submit} className="mt-3 flex flex-col gap-2 sm:flex-row">
      <label htmlFor="meal-finder-query" className="flex min-w-0 flex-1 items-center gap-2 rounded-full border border-border bg-card px-4 py-2 shadow-sm">
        <Search size={20} className="shrink-0 text-primary" aria-hidden="true" />
        <span className="sr-only">{t("Describe the meal you want")}</span>
        <input id="meal-finder-query" type="search" value={query} onChange={(event) => { setQuery(event.target.value); invalidate(); }}
          maxLength={200} placeholder={t("Try: biryani under Rs 600 near me")}
          className="min-w-0 flex-1 bg-transparent py-1 text-sm outline-none" />
      </label>
      <label htmlFor="meal-finder-area" className="sr-only">{t("Area, such as F-7")}</label>
      <input id="meal-finder-area" value={area} onChange={(event) => { setArea(event.target.value); invalidate(); }} maxLength={80}
        placeholder={t("Area, such as F-7 (optional)")}
        className="rounded-full border border-border bg-card px-4 py-2 text-sm sm:w-48" />
      <button type="submit" disabled={query.trim().length < 2 || loading}
        className="rounded-full bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground disabled:opacity-50">{loading ? t("Searching…") : t("Find meals")}</button>
    </form>
    <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
      <span className="text-muted-foreground">{t("Try one:")}</span>
      {prompts.map((prompt) => <button key={prompt} type="button" onClick={() => { setQuery(prompt); void search(prompt); }}
        className="rounded-full border border-border bg-card px-3 py-1.5 hover:border-primary focus-visible:outline-2 focus-visible:outline-primary">{prompt}</button>)}
      <Link to="/search" className="font-semibold text-primary underline">{t("More filters")}</Link>
    </div>
    <div aria-live="polite">
      {error && <p className="mt-4 text-sm text-destructive">{t(error)}</p>}
      {result?.message === "need_location" && <p className="mt-4 rounded-xl bg-secondary p-3 text-sm">{t("Add a saved delivery address or enter an area to search nearby.")}</p>}
      {result?.message === "dietary_not_verified" && <p className="mt-4 rounded-xl bg-secondary p-3 text-sm">{t("We cannot verify that dietary requirement from the current listings. Please contact the kitchen before ordering.")}</p>}
      {result?.message === "no_matches" && <p className="mt-4 rounded-xl bg-secondary p-3 text-sm">{t("No currently orderable dishes match. Try a different dish, budget or area.")}</p>}
      {result?.message === "matches" && <div className="mt-5">
        <h3 className="font-display text-lg font-bold">{t("Available matches")} · {result.total_matches}</h3>
        <p className="mt-1 text-xs text-muted-foreground">{t("Results are ranked from current listings, kitchen reviews and delivered-order history. Kitchen ratings do not rate a specific dish.")}</p>
        {result.filters.future_requested && <p className="mt-2 text-xs text-amber-800">{t("These dishes are available now. Availability later is not guaranteed.")}</p>}
        <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {result.items.map(({ dish, evidence }) => <div key={dish.id}>
            <DishCard dish={dish} />
            <div className="mt-2 space-y-1 rounded-xl bg-secondary px-3 py-2 text-xs">
              {evidence.distance_km !== null && <p>{t("{distance} km from your saved address", { distance: evidence.distance_km })}</p>}
              {evidence.previously_ordered && <p>{t("You ordered this dish before")}</p>}
              {evidence.portions_sold_30d > 0 && <p>{t("{count} portions delivered in the last 30 days", { count: evidence.portions_sold_30d })}</p>}
              {evidence.kitchen_rating !== null && <p>{t("Kitchen rating {rating}/5, adjusted from {count} reviews", { rating: evidence.kitchen_rating, count: evidence.kitchen_review_count })}</p>}
              {evidence.is_demo && <p className="font-semibold text-amber-800">{t("Fictional demo activity · checkout test only")}</p>}
            </div>
          </div>)}
        </div>
      </div>}
    </div>
  </section>;
}
