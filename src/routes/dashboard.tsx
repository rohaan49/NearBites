import { useLanguage } from "@/lib/language";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { DishPhotoPicker } from "@/components/DishPhotoPicker";
import { useAuth } from "@/lib/auth";
import { api, type Dish, type Order, type Vendor } from "@/lib/api";

export const Route = createFileRoute("/dashboard")({
  head: () => ({ meta: [{ title: "Kitchen dashboard — NearBites" }] }),
  component: Dashboard,
});

type Summary = {
  orders: number;
  delivered_orders: number;
  revenue_pkr: number;
  rating: number | null;
  top_dishes: { dish_id: string; name: string; quantity: number }[];
};
type TrustRecord = { tier: string; window_days?: number; delivered_orders?: number; review_count?: number; cancellation_rate?: number | null; open_or_resolved_hygiene_reports?: number; effect?: string };

function Dashboard() {
  const { t } = useLanguage();
  const { user, refreshUser } = useAuth();
  const [kitchen, setKitchen] = useState<Vendor | null>(null);
  const [listings, setListings] = useState<Dish[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [trust, setTrust] = useState<TrustRecord | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [kitchenForm, setKitchenForm] = useState({ name: "", chef: "", area: "", bio: "", latitude: null as number | null, longitude: null as number | null });
  const [listingForm, setListingForm] = useState({
    name: "", description: "", price_pkr: "", portion_size: "regular", portions_available: "", tag: "", is_surplus: false, prepared_at: "", order_by: "",
  });
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoToken, setPhotoToken] = useState<string | null>(null);
  const [refreshFor, setRefreshFor] = useState<string | null>(null);
  const [refreshPhoto, setRefreshPhoto] = useState<File | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stockDraft, setStockDraft] = useState<Record<string, string>>({});
  const [costDraft, setCostDraft] = useState<Record<string, string>>({});

  const load = async () => {
    try {
      const profile = await api.get<Vendor>("/seller/kitchen");
      setKitchen(profile);
      const [menu, incoming, stats, trackRecord] = await Promise.all([
        api.get<{ items: Dish[] }>("/seller/listings"),
        api.get<{ items: Order[] }>("/seller/orders"),
        api.get<Summary>("/seller/dashboard"),
        api.get<TrustRecord>("/seller/trust"),
      ]);
      setListings(menu.items);
      setOrders(incoming.items);
      setSummary(stats);
      setTrust(trackRecord);
      setError("");
    } catch (err) {
      if (!(err instanceof Error && "status" in err && err.status === 404)) {
        setError(err instanceof Error ? err.message : "Could not load dashboard");
      }
    }
  };

  useEffect(() => { if (user) void load(); }, [user]);

  const createKitchen = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    try {
      await api.post("/seller/kitchen", kitchenForm);
      await refreshUser();
      await load();
      setMessage("Kitchen created. Complete training and wait for admin approval.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create kitchen");
    } finally {
      setBusy(false);
    }
  };

  const createListing = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (!photo) throw new Error("Add a real photo of the dish.");
      const form = new FormData();
      form.append("file", photo);
      const liveSeller = user?.email !== "order-test-seller@demo.nearbites.invalid";
      if (liveSeller) {
        if (!photoToken) throw new Error("Capture a fresh dish photo with the in-app camera.");
        form.append("challenge_token", photoToken);
      }
      const uploaded = await api.post<{ url: string }>(liveSeller ? "/uploads/camera-images" : "/uploads/images", form);
      const created = await api.post<Dish>("/seller/listings", {
        name: listingForm.name,
        description: listingForm.description,
        price_pkr: Number(listingForm.price_pkr),
        portion_size: listingForm.portion_size,
        portions_available: Number(listingForm.portions_available),
        image_url: uploaded.url,
        tag: listingForm.tag || null,
        is_surplus: listingForm.is_surplus,
        prepared_at: listingForm.is_surplus && listingForm.prepared_at ? new Date(listingForm.prepared_at).toISOString() : null,
        order_by: listingForm.is_surplus && listingForm.order_by ? new Date(listingForm.order_by).toISOString() : null,
      });
      setListings((current) => [...current, created]);
      setListingForm({ name: "", description: "", price_pkr: "", portion_size: "regular", portions_available: "", tag: "", is_surplus: false, prepared_at: "", order_by: "" });
      setPhoto(null);
      setPhotoToken(null);
      setMessage("Listing sent for admin review.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not publish listing");
    } finally {
      setBusy(false);
    }
  };

  const updateDailyPhoto = async (dish: Dish) => {
    if (!refreshPhoto || !refreshToken) { setError("Capture today's food photo first."); return; }
    setBusy(true); setError("");
    try {
      const form = new FormData();
      form.append("file", refreshPhoto);
      form.append("challenge_token", refreshToken);
      const uploaded = await api.post<{ url: string }>("/uploads/camera-images", form);
      await api.patch(`/seller/listings/${dish.id}`, { image_url: uploaded.url });
      setRefreshFor(null); setRefreshPhoto(null); setRefreshToken(null);
      setMessage("Today's photo submitted for admin review. The dish can be ordered after approval.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update today's photo"); }
    finally { setBusy(false); }
  };

  const advance = async (order: Order, status: string) => {
    try {
      await api.patch("/seller/orders/" + order.id + "/status", { status });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update order");
    }
  };

  const confirmCash = async (order: Order) => {
    try {
      await api.post("/seller/orders/" + order.id + "/cash-received", {});
      await load();
      setMessage("Cash receipt recorded for this order.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not confirm cash receipt");
    }
  };

  const saveAvailability = async (dish: Dish, paused: boolean) => {
    try {
      await api.patch("/seller/listings/" + dish.id + "/availability", {
        portions_available: Number(stockDraft[dish.id] ?? dish.portions_available),
        paused,
      });
      await load();
      setMessage("Availability updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update listing");
    }
  };

  const saveCost = async (dish: Dish) => {
    try {
      const raw = costDraft[dish.id] ?? (dish.cost_per_portion_pkr == null ? "" : String(dish.cost_per_portion_pkr));
      await api.patch(`/seller/listings/${dish.id}/cost`, { cost_per_portion_pkr: raw === "" ? null : Number(raw) });
      await load();
      setMessage("Estimated portion cost saved for your private analytics.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save portion cost");
    }
  };

  return (
    <AppShell>
      <div className="px-4 pt-5">
        <h1 className="font-display text-2xl font-bold">{t("Kitchen dashboard")}</h1>
        {user?.email.endsWith("@demo.nearbites.invalid") && <p className="mt-3 rounded-xl border border-spice/30 bg-spice/10 p-3 text-sm">{t("Fictional demo kitchen and order history. Sample dishes cannot be purchased.")}</p>}
        {!user && <p className="mt-5 text-sm">{t("Please")} <Link to="/login" className="text-primary underline">{t("log in")}</Link> {t("first.")}</p>}
        {user?.role === "admin" && <p className="mt-5 text-sm">{t("Open your")} <Link to="/admin" className="text-primary underline">{t("admin workspace")}</Link>.</p>}
        {user && !user.email_verified && <p className="mt-4 text-sm">{t("Please")} <Link to="/verify-email" className="text-primary underline">{t("verify your email")}</Link> {t("before selling.")}</p>}
        {error && <p className="mt-3 text-sm text-destructive">{t(error)}</p>}
        {message && <p className="mt-3 text-sm text-mehndi">{t(message)}</p>}
        {user && user.role !== "admin" && user.email_verified && !kitchen && (
          <form onSubmit={createKitchen} className="mt-5 space-y-3 rounded-2xl border border-border bg-card p-5">
            <h2 className="font-display font-bold">{t("Create your kitchen")}</h2>
            {(["name", "chef", "area", "bio"] as const).map((key) => (
              <input key={key} required={key !== "bio"} placeholder={key === "name" ? t("Kitchen name") : key === "chef" ? t("Chef name") : key === "area" ? t("Area") : t("About your kitchen")}
                value={kitchenForm[key]} onChange={(event) => setKitchenForm((current) => ({ ...current, [key]: event.target.value }))}
                className="block w-full rounded-xl border border-border bg-background px-3 py-2 text-sm" />
            ))}
            <button type="button" onClick={() => navigator.geolocation.getCurrentPosition(
              (position) => setKitchenForm((current) => ({ ...current, latitude: position.coords.latitude, longitude: position.coords.longitude })),
              () => setError("Location access was denied. Add the area now and set coordinates later."),
            )} className="rounded-xl border border-border px-4 py-2 text-sm">
              {kitchenForm.latitude === null ? t("Add kitchen location") : t("Kitchen location added")}
            </button>
            <button disabled={busy} className="rounded-xl bg-gradient-spice px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{t("Create kitchen")}</button>
          </form>
        )}
        {kitchen && (
          <>
            <div className="mt-4 rounded-3xl bg-gradient-spice p-5 text-primary-foreground">
              <div className="font-display text-xl font-bold">{kitchen.name}</div>
              <div className="text-sm">{kitchen.area} · {t(kitchen.status.replaceAll("_", " "))}</div>
              <div className="mt-2 text-xs">{kitchen.training_verified ? t("Training verified") : t("Training or proof review pending")}</div>
              {!kitchen.location_set && (
                <button onClick={() => navigator.geolocation.getCurrentPosition(
                  async (position) => {
                    try {
                      await api.patch("/seller/kitchen", { latitude: position.coords.latitude, longitude: position.coords.longitude });
                      await load();
                    } catch (err) {
                      setError(err instanceof Error ? err.message : "Could not save location");
                    }
                  },
                  () => setError("Location access is required for delivery. Enable it and try again."),
                )} className="mt-3 rounded-xl bg-white/20 px-3 py-2 text-xs font-semibold">{t("Add map location for delivery")}</button>
              )}
            </div>
            {trust && <div className="mt-4 rounded-2xl border border-border bg-card p-4"><p className="text-sm font-bold capitalize">{t("Seller track record:")} {t(trust.tier)}</p><p className="mt-1 text-xs text-muted-foreground">{t("Last")} {trust.window_days ?? 90} {t("days ·")} {trust.delivered_orders ?? 0} {t("delivered orders ·")} {trust.review_count ?? 0} {t("reviews ·")} {trust.open_or_resolved_hygiene_reports ?? 0} {t("open or resolved hygiene reports.")} {t(trust.effect ?? "")}</p></div>}
            {!kitchen.training_verified && <Link to="/seller-training" className="mt-4 inline-block rounded-xl bg-secondary px-4 py-2 text-sm font-semibold">{t("Open seller training →")}</Link>}
            <div className="mt-5 grid grid-cols-2 gap-3">
              {[
                ["Orders this week", summary?.orders ?? 0],
                ["Delivered", summary?.delivered_orders ?? 0],
                ["Earnings", "Rs " + (summary?.revenue_pkr ?? 0)],
                ["Rating", summary?.rating ?? "No reviews"],
              ].map(([label, value]) => (
                <div key={String(label)} className="rounded-2xl border border-border bg-card p-4">
                  <div className="font-display text-xl font-bold">{value}</div>
                  <div className="text-xs text-muted-foreground">{t(String(label))}</div>
                </div>
              ))}
            </div>
            <Link to="/insights" className="mt-4 inline-block text-sm font-semibold text-primary">{t("View real order insights →")}</Link>
            {summary && summary.top_dishes.length > 0 && <section className="mt-5 rounded-2xl border border-border bg-card p-4"><h2 className="font-display font-bold">{t("Best-selling dishes this week")}</h2><div className="mt-2 space-y-2">{summary.top_dishes.map((dish) => <div key={dish.dish_id} className="flex justify-between text-sm"><span>{dish.name}</span><strong>{dish.quantity} {t("portions")}</strong></div>)}</div></section>}
            <section className="mt-6">
              <h2 className="font-display text-lg font-bold">{t("Incoming orders")}</h2>
              {orders.length === 0 && <p className="mt-2 text-sm text-muted-foreground">{t("No orders yet.")}</p>}
              <div className="mt-3 space-y-3">
                {orders.map((order) => (
                  <div key={order.id} className="rounded-2xl border border-border bg-card p-4">
                    <div className="flex justify-between text-sm font-bold"><span>#{order.id.slice(0, 8)}</span><span className="capitalize">{t(order.status.replaceAll("_", " "))}</span></div>
                    <p className="mt-2 text-sm">{order.items.map((item) => item.quantity + "× " + item.name).join(", ")}</p>
                    <p className="mt-1 text-sm">{t("Rs")} {order.total_pkr} {t("· Cash on delivery")}</p>
                    <div className="mt-3 flex gap-2">
                      {order.status === "placed" && (
                        <>
                          <button onClick={() => advance(order, "accepted")} className="rounded-xl bg-mehndi px-3 py-2 text-xs font-semibold text-white">{t("Accept")}</button>
                          <button onClick={() => advance(order, "rejected")} className="rounded-xl bg-destructive px-3 py-2 text-xs font-semibold text-white">{t("Reject")}</button>
                        </>
                      )}
                      {order.status === "accepted" && <button onClick={() => advance(order, "cooking")} className="rounded-xl bg-gradient-spice px-3 py-2 text-xs font-semibold text-white">{t("Start cooking")}</button>}
                      {order.status === "cooking" && <button onClick={() => advance(order, "ready")} className="rounded-xl bg-gradient-spice px-3 py-2 text-xs font-semibold text-white">{t("Mark ready")}</button>}
                      {order.status === "ready" && <button onClick={() => advance(order, "out_for_delivery")} className="rounded-xl bg-gradient-spice px-3 py-2 text-xs font-semibold text-white">{t("Out for delivery")}</button>}
                      {order.status === "out_for_delivery" && <button onClick={() => advance(order, "delivered")} className="rounded-xl bg-gradient-spice px-3 py-2 text-xs font-semibold text-white">{t("Confirm delivered")}</button>}
                      {order.status === "delivered" && order.payment_status === "unpaid" && <button onClick={() => { if (window.confirm(t("Confirm you received the full cash amount from this buyer?"))) void confirmCash(order); }} className="rounded-xl bg-mehndi px-3 py-2 text-xs font-semibold text-white">{t("Confirm cash received")}</button>}
                    </div>
                  </div>
                ))}
              </div>
            </section>
            <section className="mt-6">
              <h2 className="font-display text-lg font-bold">{t("Your listings")}</h2>
              {listings.length === 0 && <p className="mt-2 text-sm text-muted-foreground">{t("No listings yet.")}</p>}
              <div className="mt-3 space-y-2">
                {listings.map((dish) => (
                  <div key={dish.id} className="rounded-xl border border-border bg-card p-3 text-sm">
                    <div className="flex justify-between gap-3">
                      <span className="font-semibold">{dish.name} {t("· Rs")} {dish.price_pkr}</span>
                      <span className="capitalize text-muted-foreground">{t(dish.status.replaceAll("_", " "))}</span>
                    </div>
                    {dish.is_surplus && <p className="mt-1 text-xs text-muted-foreground">{t("Extra prepared portions")} · {t("Order before")} {dish.order_by ? new Date(dish.order_by).toLocaleString() : "—"}{dish.orderable_now === false ? ` · ${t("Expired")}` : ""}</p>}
                    <div className="mt-2 flex items-center gap-2">
                      <label className="text-xs">{t("Portions")}
                        <input type="number" min="0" value={stockDraft[dish.id] ?? dish.portions_available}
                          onChange={(event) => setStockDraft((current) => ({ ...current, [dish.id]: event.target.value }))}
                          className="ms-2 w-20 rounded-lg border border-border bg-background px-2 py-1" />
                      </label>
                      <button onClick={() => saveAvailability(dish, dish.status === "paused")} className="rounded-lg bg-secondary px-2 py-1 text-xs">{t("Save stock")}</button>
                      {["approved", "paused"].includes(dish.status) && (
                        <button onClick={() => saveAvailability(dish, dish.status === "approved")} className="rounded-lg bg-secondary px-2 py-1 text-xs">
                          {dish.status === "approved" ? t("Pause") : t("Resume")}
                        </button>
                      )}
                    </div>
                    {dish.photo_policy_required && <div className="mt-3 rounded-xl bg-secondary/60 p-3 text-xs">
                      <p>{dish.fresh_photo ? `${t("Today's camera photo:")} ${dish.photo_captured_at ? new Date(dish.photo_captured_at).toLocaleString() : t("captured")}` : t("Today's food photo is needed before buyers can order.")}</p>
                      <button type="button" onClick={() => { setRefreshFor(dish.id); setRefreshPhoto(null); setRefreshToken(null); }} className="mt-2 rounded-lg border border-border px-3 py-1 font-semibold">{t("Capture today's food photo")}</button>
                      {refreshFor === dish.id && <div className="mt-2 space-y-2"><DishPhotoPicker photo={refreshPhoto} onChange={setRefreshPhoto} cameraOnly onCaptureToken={setRefreshToken} /><button type="button" disabled={busy || !refreshPhoto} onClick={() => void updateDailyPhoto(dish)} className="rounded-lg bg-primary px-3 py-2 font-semibold text-primary-foreground disabled:opacity-50">{t("Submit photo for review")}</button></div>}
                    </div>}
                    <div className="mt-3 flex flex-wrap items-end gap-2"><label className="text-xs">{t("Your cost per portion (optional, private)")}
                      <input type="number" min="0" value={costDraft[dish.id] ?? (dish.cost_per_portion_pkr == null ? "" : String(dish.cost_per_portion_pkr))} onChange={(event) => setCostDraft((current) => ({ ...current, [dish.id]: event.target.value }))} placeholder={t("Rs")} className="ms-2 w-24 rounded-lg border border-border bg-background px-2 py-1" />
                    </label><button type="button" onClick={() => void saveCost(dish)} className="rounded-lg bg-secondary px-2 py-1 text-xs">{t("Save cost")}</button></div>
                  </div>
                ))}
              </div>
            </section>
            {!kitchen.training_verified || kitchen.status !== "active" ? (
              <div id="add-dish" className="mt-6 scroll-mt-24 rounded-2xl border border-border bg-card p-5">
                <h2 className="font-display font-bold">{t("Add a dish")}</h2>
                <p className="mt-2 text-sm text-muted-foreground">{t("Finish seller training and get your kitchen approved to submit a listing for review.")}</p>
                <Link to="/seller-training" className="mt-3 inline-block text-sm font-semibold text-primary underline">{t("View training progress")}</Link>
              </div>
            ) : (
              <form id="add-dish" onSubmit={createListing} className="mt-6 scroll-mt-24 space-y-3 rounded-2xl border border-border bg-card p-5">
                <h2 className="font-display font-bold">{t("Add a dish")}</h2>
                <input required placeholder={t("Dish name")} value={listingForm.name} onChange={(event) => setListingForm((current) => ({ ...current, name: event.target.value }))} className="w-full rounded-xl border border-border bg-background p-3 text-sm" />
                <textarea required minLength={10} placeholder={t("Ingredients, allergens, and description")} value={listingForm.description} onChange={(event) => setListingForm((current) => ({ ...current, description: event.target.value }))} className="w-full rounded-xl border border-border bg-background p-3 text-sm" />
                <div className="grid grid-cols-2 gap-2">
                  <input required type="number" min="1" placeholder={t("Price in PKR")} value={listingForm.price_pkr} onChange={(event) => setListingForm((current) => ({ ...current, price_pkr: event.target.value }))} className="rounded-xl border border-border bg-background p-3 text-sm" />
                  <input required type="number" min="0" placeholder={t("Portions")} value={listingForm.portions_available} onChange={(event) => setListingForm((current) => ({ ...current, portions_available: event.target.value }))} className="rounded-xl border border-border bg-background p-3 text-sm" />
                </div>
                <select value={listingForm.portion_size} onChange={(event) => setListingForm((current) => ({ ...current, portion_size: event.target.value }))} className="w-full rounded-xl border border-border bg-background p-3 text-sm">
                  <option value="small">{t("Small")}</option><option value="regular">{t("Regular")}</option><option value="large">{t("Large")}</option>
                </select>
                <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={listingForm.is_surplus} onChange={(event) => setListingForm((current) => ({ ...current, is_surplus: event.target.checked, prepared_at: "", order_by: "" }))} />{t("These are extra portions already prepared")}</label>
                {listingForm.is_surplus && <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm">{t("Prepared at")}<input required type="datetime-local" value={listingForm.prepared_at} onChange={(event) => setListingForm((current) => ({ ...current, prepared_at: event.target.value }))} className="mt-1 w-full rounded-xl border border-border bg-background p-3" /></label>
                  <label className="text-sm">{t("Order before")}<input required type="datetime-local" value={listingForm.order_by} onChange={(event) => setListingForm((current) => ({ ...current, order_by: event.target.value }))} className="mt-1 w-full rounded-xl border border-border bg-background p-3" /></label>
                  <p className="sm:col-span-2 text-xs text-muted-foreground">{t("The ordering window is at most 24 hours after preparation. This deadline does not verify food safety.")}</p>
                </div>}
                <DishPhotoPicker photo={photo} onChange={setPhoto} cameraOnly={user?.email !== "order-test-seller@demo.nearbites.invalid"} onCaptureToken={setPhotoToken} />
                <button disabled={busy} className="rounded-xl bg-gradient-spice px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{t("Submit for review")}</button>
              </form>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
