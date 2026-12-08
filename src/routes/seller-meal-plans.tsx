import { useLanguage } from "@/lib/language";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, api, type Dish } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { MEALS_PER_DAY, WEEKDAYS, mealButton, mealInput, mealSecondary, type Delivery, type Plan } from "@/lib/meal-plans";

export const Route = createFileRoute("/seller-meal-plans")({
  head: () => ({ meta: [{ title: "Manage meal plans — NearBites" }] }),
  component: SellerMealPlans,
});

type ScheduleRow = Delivery & { plan_name: string; buyer_name: string; delivery_address: string | null };
type Schedule = { today: string; start: string; end: string; items: ScheduleRow[] };

function SellerMealPlans() {
  const { t, formatDate, formatTime, money } = useLanguage();
  const { user, hydrated } = useAuth();
  const client = useQueryClient();
  const [editor, setEditor] = useState<Plan | "new" | null>(null);
  const [week, setWeek] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const enabled = !!user && user.role !== "admin";
  const plans = useQuery({
    queryKey: ["seller-meal-plans", user?.id],
    queryFn: () => api.get<{ items: Plan[]; kitchen_name: string; is_sample_kitchen: boolean; can_publish: boolean }>("/seller/meal-plans"),
    enabled, retry: false,
  });
  const schedule = useQuery({
    queryKey: ["seller-meal-deliveries", user?.id, week],
    queryFn: () => api.get<Schedule>("/seller/meal-deliveries" + (week ? "?start=" + week : "")),
    enabled: enabled && !!plans.data,
  });
  const listings = useQuery({
    queryKey: ["seller-meal-dishes", user?.id],
    queryFn: () => api.get<{ items: Dish[] }>("/seller/listings"),
    enabled: enabled && !!editor,
  });

  async function update(path: string, status?: string) {
    setBusy(true);
    setError("");
    try {
      if (status) await api.patch(path, { status });
      else await api.post(path, {});
      await Promise.all([plans.refetch(), schedule.refetch(), client.invalidateQueries({ queryKey: ["meal-plans"] })]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the change");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6 px-4 pt-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="font-display text-3xl font-bold">{t("Manage meal plans")}</h1>
            <p className="mt-2 text-sm text-muted-foreground">{t("Set a weekly menu and see what subscribers have booked.")}</p>
            {plans.data && <p className="mt-1 text-sm font-semibold text-primary">{plans.data.kitchen_name}</p>}
          </div>
          {plans.data && !plans.data.is_sample_kitchen && <button onClick={() => setEditor("new")} className={mealButton}>{t("New plan")}</button>}
        </header>
        {!hydrated && <p>{t("Loading your account…")}</p>}
        {hydrated && !user && <p><Link to="/login" className="font-semibold text-primary">{t("Log in")}</Link> {t("to manage your kitchen’s meal plans.")}</p>}
        {user?.role === "admin" && <p>{t("Sign in as a seller to manage meal plans.")}</p>}
        {plans.error instanceof ApiError && plans.error.status === 404 ? (
          <p>{t("Create your kitchen on the")} <Link to="/dashboard" className="font-semibold text-primary">{t("kitchen dashboard")}</Link> {t("to get started.")}</p>
        ) : plans.error && <p role="alert" className="text-destructive">{t(plans.error.message)}</p>}
        {plans.isLoading && <p>{t("Loading meal plans…")}</p>}
        {error && <p role="alert" className="text-destructive">{t(error)}</p>}
        {plans.data?.is_sample_kitchen ? <p className="rounded-xl bg-muted p-3 text-sm">{t("This sample kitchen is a preview and cannot publish meal plans. To demonstrate editable plans and orderable dishes, sign in as order-test-seller@demo.nearbites.invalid.")}</p>
          : plans.data && !plans.data.can_publish && <p className="rounded-xl bg-muted p-3 text-sm">{t("Your kitchen needs active approval, current training, and a map location to publish.")}</p>}
        {editor && plans.data && (
          listings.data ? <PlanEditor key={editor === "new" ? "new" : editor.id} plan={editor === "new" ? null : editor}
            dishes={listings.data.items.filter((dish) => dish.status === "approved" && !dish.is_surplus)}
            canPublish={plans.data.can_publish} sampleKitchen={plans.data.is_sample_kitchen} close={() => setEditor(null)} saved={async () => {
              await Promise.all([plans.refetch(), client.invalidateQueries({ queryKey: ["meal-plans"] })]);
              setEditor(null);
            }} /> : listings.error ? <p role="alert">{t(listings.error.message)}</p> : <p>{t("Loading approved dishes…")}</p>
        )}
        {plans.data?.items.length === 0 && <p className="rounded-xl border border-border p-4 text-sm">{t("Create your first plan using dishes your kitchen already has approved.")}</p>}
        {plans.data?.items.map((plan) => (
          <article key={plan.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-4">
            <div>
              <h2 className="font-display text-xl font-bold">{plan.is_demo ? t(plan.name) : plan.name}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{plan.published ? t("Published") : t("Draft")} · {Object.keys(plan.menu).length} {t("days a week ·")} {formatTime(plan.delivery_time)} {t("PKT")}</p>
              {plan.is_demo && <p className="mt-1 text-sm font-semibold text-primary">{t("Fictional demo")}</p>}
            </div>
            <div className="flex gap-2">
              <button className={mealSecondary} disabled={busy} onClick={() => setEditor(plan)}>{t("Edit")}</button>
              {plan.published && <button className={mealSecondary} disabled={busy}
                onClick={() => void update(`/seller/meal-plans/${plan.id}/unpublish`)}>{t("Unpublish")}</button>}
            </div>
          </article>
        ))}
        {plans.data && <section className="rounded-2xl border border-border bg-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-xl font-bold">{t("Scheduled deliveries")}</h2>
              {schedule.data && <p className="text-sm text-muted-foreground">{formatDate(schedule.data.start)} – {formatDate(schedule.data.end)}</p>}
            </div>
            <label className="text-sm">{t("Week starting")}
              <input type="date" className={mealInput} value={week || schedule.data?.start || ""} onChange={(event) => setWeek(event.target.value)} />
            </label>
          </div>
          {schedule.isPending && <p className="mt-3 text-sm">{t("Loading deliveries…")}</p>}
          {schedule.error && <p role="alert" className="mt-3 text-sm text-destructive">{t(schedule.error.message)}</p>}
          {schedule.data?.items.length === 0 && <p className="mt-3 text-sm text-muted-foreground">{t("No meals are booked for this week.")}</p>}
          <ul className="mt-3 divide-y divide-border">
            {schedule.data?.items.map((row) => (
              <li key={row.id} className="flex flex-wrap justify-between gap-3 py-3 text-sm">
                <div>
                  <p className="font-semibold">{formatDate(row.date)} · {formatTime(row.time)} · {t(row.dish_name)}</p>
                  <p className="text-muted-foreground">{t(row.plan_name)} · {row.buyer_name} · {money(row.total_pkr)} {t("cash on delivery")}</p>
                  {row.delivery_address && <p>{row.delivery_address}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="capitalize">{t(row.status)}</span>
                  {row.status === "scheduled" && row.date === schedule.data.today && (
                    <button className={mealButton} disabled={busy} onClick={() => void update("/seller/meal-deliveries/" + row.id, "preparing")}>{t("Start preparing")}</button>
                  )}
                  {row.status === "preparing" && (
                    <button className={mealButton} disabled={busy} onClick={() => void update("/seller/meal-deliveries/" + row.id, "delivered")}>{t("Mark delivered")}</button>
                  )}
                  {["scheduled", "preparing", "unavailable", "missed"].includes(row.status) && (
                    <button className={mealSecondary} disabled={busy} onClick={() => {
                      if (window.confirm(t("Cancel this scheduled delivery?"))) void update("/seller/meal-deliveries/" + row.id, "cancelled");
                    }}>{t("Cancel meal")}</button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>}
      </div>
    </AppShell>
  );
}

function PlanEditor({ plan, dishes, canPublish, sampleKitchen, close, saved }: {
  plan: Plan | null; dishes: Dish[]; canPublish: boolean; sampleKitchen: boolean; close: () => void; saved: () => Promise<void>;
}) {
  const { t, money } = useLanguage();
  const [name, setName] = useState(plan?.name ?? "");
  const [prices, setPrices] = useState<Record<string, string>>(Object.fromEntries(
    Object.values(plan?.menu ?? {}).flat().map((dish) => [dish.id, String(dish.price_pkr)]),
  ));
  const [time, setTime] = useState(plan?.delivery_time ?? "13:00");
  const [capacity, setCapacity] = useState(plan?.capacity.toString() ?? "10");
  const [menu, setMenu] = useState<Record<string, string[]>>(
    Object.fromEntries(Object.entries(plan?.menu ?? {}).map(([day, options]) => [day, options.slice(0, MEALS_PER_DAY).map((dish) => dish.id)])),
  );
  const trimmedDays = Object.entries(plan?.menu ?? {}).filter(([, options]) => options.length > MEALS_PER_DAY).map(([day]) => WEEKDAYS[Number(day)]);
  const listingPrice = (id: string) => dishes.find((dish) => dish.id === id)?.price_pkr;
  const choose = (day: number, slot: number, id: string) => {
    const options = [...(menu[day] ?? [])];
    options[slot] = id;
    setMenu({ ...menu, [day]: options });
    if (id && prices[id] == null) setPrices({ ...prices, [id]: String(listingPrice(id) ?? "") });
  };
  const [published, setPublished] = useState(!!plan?.published && canPublish);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const selected = Object.fromEntries(Object.entries(menu).map(([day, options]) => [day, options.filter(Boolean)] as [string, string[]])
      .filter(([, options]) => options.length)) as Record<string, string[]>;
    if (!Object.keys(selected).length) {
      setError("Choose a dish for at least one day.");
      setBusy(false);
      return;
    }
    const ids = [...new Set(Object.values(selected).flat())];
    const dish_prices = Object.fromEntries(ids.map((id) => [id, Number(prices[id] ?? listingPrice(id) ?? 0)]));
    if (Object.values(dish_prices).some((value) => !Number.isInteger(value) || value < 1 || value > 50000)) {
      setError("Enter a valid price for each selected meal."); setBusy(false); return;
    }
    const payload = { name, price_pkr: Math.min(...Object.values(dish_prices)), dish_prices, capacity: Number(capacity), delivery_time: time, menu: selected, published };
    try {
      if (plan) await api.patch("/seller/meal-plans/" + plan.id, payload);
      else await api.post("/seller/meal-plans", payload);
      await saved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save meal plan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="rounded-2xl border border-border bg-card p-5">
      <h2 className="font-display text-xl font-bold">{plan ? t("Edit plan") : t("New weekly menu")}</h2>
      <fieldset disabled={busy} className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-semibold">{t("Plan name")}<input className={mealInput} required minLength={2} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} /></label>
        <label className="text-sm font-semibold">{t("Delivery time (Pakistan)")}<input className={mealInput} required type="time" value={time} onChange={(event) => setTime(event.target.value)} /></label>
        <label className="text-sm font-semibold">{t("Daily capacity for this plan")}<input className={mealInput} required type="number" min={1} max={100} value={capacity} onChange={(event) => setCapacity(event.target.value)} /></label>
      </fieldset>
      <p className="mt-4 text-sm text-muted-foreground">{t("Offer up to two approved dishes on each day. Each meal uses the dish's listing price unless you set a meal-plan price. Changes apply only to new bookings.")}</p>
      {trimmedDays.length > 0 && <p role="status" className="mt-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">{t("Plans now allow two meals a day. Only the first two meals were kept on:")} {trimmedDays.map((day) => t(day)).join(", ")}. {t("Save to confirm.")}</p>}
      {!sampleKitchen && dishes.length > 0 && <p className="mt-2 text-sm">{t("Want another meal? Add any dish on your")} <Link to="/dashboard" hash="add-dish" className="font-semibold text-primary underline">{t("kitchen dashboard")}</Link>{t(". After admin approval, it will appear in these menus. Each kitchen sees only its own dishes.")}</p>}
      {dishes.length === 0 ? <p role="status" className="mt-3 rounded-xl border border-border bg-muted p-4 text-sm">{t("You have no approved regular dishes yet, so there is nothing to put on a day. Add a dish on your")} <Link to="/dashboard" hash="add-dish" className="font-semibold text-primary underline">{t("kitchen dashboard")}</Link> {t("and wait for admin approval, then come back to build the menu.")}</p> : (
      <fieldset disabled={busy} className="mt-3 grid gap-3">
        {WEEKDAYS.map((day, index) => {
          const chosen = (menu[index] ?? []).filter(Boolean);
          return (
          <section key={day} aria-labelledby={`day-${index}`} className={`rounded-xl border p-3 ${chosen.length ? "border-primary bg-primary/5" : "border-border"}`}>
            <div className="flex items-baseline justify-between gap-2">
              <h3 id={`day-${index}`} className="text-sm font-semibold">{t(day)}</h3>
              <span className="text-xs text-muted-foreground">{chosen.length ? t("{count} of 2 meals", { count: chosen.length }) : t("No meals · day off")}</span>
            </div>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {Array.from({ length: MEALS_PER_DAY }, (_, slot) => {
                const selected = menu[index]?.[slot] ?? "";
                const listed = selected ? listingPrice(selected) : undefined;
                return <div key={slot} className="rounded-lg border border-border bg-background p-2">
                  <label className="block text-xs font-semibold">{t("Meal {number}", { number: slot + 1 })}
                    <select className={mealInput} value={selected} onChange={(event) => choose(index, slot, event.target.value)}>
                      <option value="">{t("No dish")}</option>
                      {selected && !dishes.some((dish) => dish.id === selected) && <option value={selected}>{t("Unavailable dish")}</option>}
                      {dishes.map((dish) => <option key={dish.id} value={dish.id}
                        disabled={dish.id !== selected && menu[index]?.includes(dish.id)}>{dish.name}</option>)}
                    </select>
                  </label>
                  {selected && <label className="mt-2 block text-xs font-semibold">{t("Price for this meal (Rs)")}
                    <input className={mealInput} type="number" min={1} max={50000} required value={prices[selected] ?? String(listed ?? "")}
                      onChange={(event) => setPrices({ ...prices, [selected]: event.target.value })} />
                    {listed != null && <span className="mt-1 block font-normal text-muted-foreground">{t("Listing price {price}", { price: money(listed) })}{prices[selected] != null && Number(prices[selected]) !== listed && <> · <button type="button" className="font-semibold text-primary underline" onClick={() => setPrices({ ...prices, [selected]: String(listed) })}>{t("Use listing price")}</button></>}</span>}
                  </label>}
                </div>;
              })}
            </div>
          </section>);
        })}
        <p className="text-xs text-muted-foreground">{t("A dish's price is shared by every day it appears on.")}</p>
      </fieldset>)}
      <label className="mt-4 flex items-center gap-2 text-sm">
        <input type="checkbox" checked={published} disabled={!canPublish || busy} onChange={(event) => setPublished(event.target.checked)} /> {t("Publish for buyers")}
      </label>
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{t(error)}</p>}
      <div className="mt-4 flex gap-2">
        <button className={mealButton} disabled={busy || !dishes.length}>{busy ? t("Saving…") : t("Save plan")}</button>
        <button type="button" className={mealSecondary} disabled={busy} onClick={close}>{t("Close")}</button>
      </div>
    </form>
  );
}
