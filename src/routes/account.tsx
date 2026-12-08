import { useLanguage } from "@/lib/language";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import { useQuery } from "@tanstack/react-query";
import { api, type Address } from "@/lib/api";
import { lessonStatus, useSellerTraining } from "@/lib/seller-training";

export const Route = createFileRoute("/account")({
  head: () => ({ meta: [{ title: "Account — NearBites" }] }),
  component: AccountPage,
});

function AccountPage() {
  const { t } = useLanguage();
  const { user, logout, refreshUser, switchWorkspace } = useAuth();
  const { role } = useCart();
  const navigate = useNavigate();
  const [name, setName] = useState(user?.name || "");
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    setName(user?.name || "");
    if (user) {
      api.get<{ items: Address[] }>("/users/me/addresses")
        .then((result) => setAddresses(result.items))
        .catch((err) => setError(err instanceof Error ? err.message : "Could not load addresses"));
    }
  }, [user]);

  const saveName = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      await api.patch("/users/me", { name });
      await refreshUser();
      setMessage("Profile saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile");
    }
  };

  return (
    <AppShell>
      <div className="px-4 pt-5">
        <h1 className="font-display text-2xl font-bold">{t("Your account")}</h1>
        {!user ? (
          <p className="mt-6 text-sm">{t("Please")} <Link to="/login" className="text-primary underline">{t("log in")}</Link> {t("to manage your account.")}</p>
        ) : (
          <>
            <div className="mt-4 rounded-3xl bg-gradient-spice p-6 text-primary-foreground">
              <div className="font-display text-xl font-bold">{user.name}</div>
              <div className="text-sm">{user.email}</div>
              <div className="mt-2 text-xs">{user.email_verified ? t("Email verified") : t("Email verification required")}</div>
            </div>
            <SellerTrainingCard />
            {error && <p className="mt-3 text-sm text-destructive">{t(error)}</p>}
            {message && <p className="mt-3 text-sm text-mehndi">{t(message)}</p>}
            <form onSubmit={saveName} className="mt-5 rounded-2xl border border-border bg-card p-4">
              <label className="text-sm font-semibold">{t("Name")}
                <input value={name} onChange={(event) => setName(event.target.value)} required minLength={2}
                  className="mt-2 block w-full rounded-xl border border-border bg-background px-3 py-2" />
              </label>
              <button className="mt-3 rounded-xl bg-gradient-spice px-4 py-2 text-sm font-semibold text-white">{t("Save profile")}</button>
            </form>
            <section className="mt-5 rounded-2xl border border-border bg-card p-4">
              <h2 className="font-display font-bold">{t("Saved addresses")}</h2>
              {addresses.length === 0 && <p className="mt-2 text-sm text-muted-foreground">{t("No addresses yet. Add one during checkout.")}</p>}
              {addresses.map((address) => (
                <div key={address.id} className="mt-2 border-t border-border pt-2 text-sm">{address.label}: {address.line1}, {address.area}, {address.city}</div>
              ))}
            </section>
            {user.role === "admin" ? <Link to="/admin" className="mt-5 inline-block text-sm font-semibold text-primary">{t("Open admin workspace →")}</Link> : <section className="mt-5 rounded-2xl border border-border bg-card p-4">
              <h2 className="font-display font-bold">{t("Your workspace")}</h2>
              <p className="mt-1 text-xs text-muted-foreground">{t("Use the same login to buy meals or manage a kitchen. Selling requires training and approval.")}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {(["student", "vendor"] as const).map((option) => (
                  <button key={option} onClick={async () => {
                    try {
                      await switchWorkspace(option === "student" ? "buyer" : "seller");
                      navigate({ to: option === "student" ? "/" : "/dashboard" });
                    } catch (err) {
                      setError(err instanceof Error ? err.message : "Could not save preference");
                    }
                  }}
                    className={"rounded-full border px-4 py-2 text-sm " + (role === option ? "bg-gradient-spice text-white" : "bg-background")}>
                    {option === "student" ? t("Continue as buyer") : t("Continue as seller")}
                  </button>
                ))}
              </div>
              {(role === "vendor" || role === "both") && <Link to="/dashboard" className="mt-4 inline-block text-sm font-semibold text-primary">{t("Open kitchen dashboard →")}</Link>}
            </section>}
            <button onClick={async () => { await logout(); navigate({ to: "/login" }); }}
              className="mt-5 w-full rounded-xl border border-border bg-card py-3 text-sm font-semibold text-destructive">{t("Sign out")}</button>
          </>
        )}
      </div>
    </AppShell>
  );
}

function SellerTrainingCard() {
  const { t } = useLanguage();
  const training = useSellerTraining(true);
  const titles = useQuery({
    queryKey: ["training-modules"],
    enabled: !!training.data,
    staleTime: Infinity,
    queryFn: () => api.get<{ items: { id: string; title: string }[] }>("/training/modules"),
  });
  const state = training.data;
  if (!state) return null;
  const title = (id: string) => titles.data?.items.find((item) => item.id === id)?.title ?? id.replaceAll("-", " ");
  const open = state.modules.filter((module) => !module.completed);
  if (state.training_verified) {
    return <section className="mt-4 rounded-2xl border border-mehndi/40 bg-mehndi/10 p-4">
      <p className="flex items-center gap-2 font-display font-bold text-mehndi"><span aria-hidden className="grid h-6 w-6 place-items-center rounded-full bg-mehndi text-sm text-white">✓</span>{t("Verified seller")}</p>
      <p className="mt-1 text-sm">{t("All food-safety training is complete and approved.")}</p>
      <Link to="/seller-training" className="mt-2 inline-block text-sm font-semibold text-primary underline">{t("View training record")}</Link>
    </section>;
  }
  return <section className="mt-4 rounded-2xl border border-amber-300 bg-amber-50 p-4">
    <h2 className="font-display font-bold">{state.retraining_at ? t("Retraining required") : t("Seller training in progress")}</h2>
    <p className="mt-1 text-sm">{state.retraining_at ? t("An admin asked you to repeat training before your kitchen can sell again.") : t("Finish these lessons to get verified and start selling.")}</p>
    <ul className="mt-3 space-y-1 text-sm">{open.map((module) => <li key={module.module_id} className="flex flex-wrap justify-between gap-2 rounded-lg bg-background px-3 py-2">
      <span className="font-semibold">{t(title(module.module_id))}</span>
      <span className={module.proof_status === "rejected" ? "text-destructive" : "text-muted-foreground"}>{t(lessonStatus(module))}{module.rejection_reason ? `: ${module.rejection_reason}` : ""}</span>
    </li>)}</ul>
    <Link to="/seller-training" className="mt-3 inline-block rounded-xl bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground">{t("Continue training →")}</Link>
  </section>;
}
