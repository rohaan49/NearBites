import { LanguageSwitch, useLanguage } from "@/lib/language";
import { Link, useRouterState, useNavigate } from "@tanstack/react-router";
import { Home, Search, ShoppingBag, ClipboardList, User, BarChart3, BookOpen, CalendarDays } from "lucide-react";
import { useCart } from "@/lib/cart";
import { useAuth } from "@/lib/auth";
import { useSellerTraining } from "@/lib/seller-training";
import type { ReactNode } from "react";

export function AppShell({ children }: { children: ReactNode }) {
  const { t } = useLanguage();
  const path = useRouterState({ select: (r) => r.location.pathname });
  const { count, addPulse, role } = useCart();
  const { user, logout, switchWorkspace } = useAuth();
  const navigate = useNavigate();
  const sellerMode = Boolean(user && user.role !== "admin" && (role === "vendor" || role === "both"));

  const buyerNav = [
    { to: "/", label: "Home", icon: Home },
    { to: "/search", label: "Search", icon: Search },
    { to: "/meal-plans", label: "Plans", icon: CalendarDays },
    { to: "/cart", label: "Cart", icon: ShoppingBag, badge: count },
    { to: "/orders", label: "Orders", icon: ClipboardList },
    { to: "/account", label: "Me", icon: User },
  ] as const;
  const training = useSellerTraining(sellerMode);
  const onboarding = !!training.data && !training.data.training_verified && !training.data.training_exempt_for_local_demo;
  const sellerNav = [
    { to: "/dashboard", label: "Kitchen", icon: BarChart3 },
    ...(onboarding ? [{ to: "/seller-training", label: "Training", icon: BookOpen } as const] : []),
    { to: "/seller-meal-plans", label: "Plans", icon: CalendarDays },
    { to: "/insights", label: "Insights", icon: BarChart3 },
    { to: "/account", label: "Me", icon: User },
  ] as const;
  const nav = sellerMode ? sellerNav : buyerNav;

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-40 backdrop-blur-xl bg-background/70 border-b border-border/60">
        <div className="mx-auto max-w-2xl md:max-w-5xl px-4 min-h-14 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-1.5">
          <Link to="/" dir="ltr" className="flex items-center gap-2">
            <span className="h-8 w-8 rounded-full bg-gradient-spice grid place-items-center text-primary-foreground font-display font-bold shadow-warm">
              n
            </span>
            <span className="font-display text-lg font-bold tracking-tight">
              near<span className="text-primary">bites</span>
            </span>
          </Link>

          <nav className="order-last hidden w-full min-w-0 items-center justify-center gap-1 overflow-x-auto md:flex">
            {nav.map((n) => {
              const active = n.to === "/" ? path === "/" : path.startsWith(n.to);
              const Icon = n.icon;
              return (
                <Link
                  key={n.to}
                  to={n.to}
                  className={`relative flex shrink-0 items-center gap-2 px-3.5 py-2 rounded-full text-sm font-medium transition ${
                    active
                      ? "bg-gradient-spice text-primary-foreground shadow-warm"
                      : "text-muted-foreground hover:text-foreground hover:bg-muted"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {t(n.label)}
                  {"badge" in n && n.badge ? (
                    <span key={addPulse} className={`h-5 min-w-5 px-1 rounded-full bg-spice text-white text-[10px] font-bold grid place-items-center ${addPulse ? "cart-count-pop" : ""}`}>
                      {n.badge}
                    </span>
                  ) : null}
                </Link>
              );
            })}
          </nav>

          <div className="flex flex-wrap items-center justify-end gap-2"><LanguageSwitch />
          {user ? (
            <div className="flex items-center gap-2">
              {user.role !== "admin" && <button type="button" onClick={async () => {
                const next = sellerMode ? "buyer" : "seller";
                try {
                  await switchWorkspace(next);
                  navigate({ to: next === "seller" ? "/dashboard" : "/" });
                } catch {
                  navigate({ to: "/choose-mode" });
                }
              }} className="text-xs px-3 py-1.5 rounded-full border border-border bg-card font-semibold text-primary">{sellerMode ? t("Switch to buying") : t("Switch to selling")}</button>}
              <Link to="/account" className="hidden sm:inline text-xs px-3 py-1.5 rounded-full border border-border bg-card text-muted-foreground hover:text-foreground transition">
                {user.name.split(" ")[0]} · {user.role === "admin" ? t("Admin") : sellerMode ? t("Seller") : t("Buyer")}
              </Link>
              <button
                onClick={async () => {
                  await logout();
                  navigate({ to: "/login" });
                }}
                className="text-xs px-3 py-1.5 rounded-full border border-border bg-card text-muted-foreground hover:text-foreground transition"
              >
                {t("Log out")}
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <Link to="/login" className="text-xs px-3 py-1.5 rounded-full border border-border bg-card text-muted-foreground hover:text-foreground transition">
                {t("Log in")}
              </Link>
              <Link to="/signup" className="text-xs px-3 py-1.5 rounded-full bg-gradient-spice text-primary-foreground font-semibold shadow-warm">
                {t("Sign up")}
              </Link>
            </div>
          )}</div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-2xl md:max-w-5xl pb-24 md:pb-12">{children}</main>

      <nav className="md:hidden fixed bottom-3 left-1/2 -translate-x-1/2 z-50 w-[calc(100%-1.5rem)] max-w-md">

        <div className="bg-card/95 backdrop-blur-xl border border-border rounded-full shadow-warm px-2 py-2 flex items-center justify-between">
          {nav.map((n) => {
            const active = n.to === "/" ? path === "/" : path.startsWith(n.to);
            const Icon = n.icon;
            return (
              <Link
                key={n.to}
                to={n.to}
                className={`relative flex min-w-0 flex-1 flex-col items-center justify-center px-1 py-1.5 rounded-full transition ${
                  active ? "bg-gradient-spice text-primary-foreground shadow-warm" : "text-muted-foreground"
                }`}
              >
                <Icon className="h-5 w-5" />
                <span className="mt-0.5 text-[10px] font-medium">{t(n.label)}</span>
                {"badge" in n && n.badge ? (
                  <span key={addPulse} className={`absolute -top-2 -end-2 grid h-6 min-w-6 place-items-center rounded-full border-2 border-card bg-primary px-1 text-[11px] font-extrabold text-primary-foreground shadow-[0_3px_12px_rgba(125,48,22,.38)] ${addPulse ? "cart-count-pop" : ""}`}>
                    {n.badge}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
