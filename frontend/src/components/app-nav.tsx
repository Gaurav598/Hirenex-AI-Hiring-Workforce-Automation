"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Menu, Radio, X } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { TipButton } from "@/components/tip-button";

const links = [
  { href: "/", label: "Overview", tip: "Home and system status" },
  { href: "/hiring", label: "AI Hiring", tip: "Jobs, agents, screening calls & bulk import" },
  { href: "/search", label: "Search & Outreach", tip: "Find people and inspect campaigns" },
  { href: "/dashboard", label: "Analytics", tip: "Executive KPIs, funnel & call answers" },
  { href: "/attendance", label: "Attendance", tip: "100 sites, PIN check-in & CSV export" },
  { href: "/design", label: "Architecture", tip: "No-smartphone design & hardening blueprint" },
];

export function AppNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let active = true;
    api
      .get<{ ok: boolean }>("/api/health")
      .then((res) => {
        if (active) setApiOnline(!!res.ok);
      })
      .catch(() => {
        if (active) setApiOnline(false);
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  return (
    <header className="sticky top-0 z-50 border-b border-border bg-white/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link href="/" className="flex min-w-0 items-center gap-2.5" title="Go to overview">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-teal-700 text-white shadow-sm">
            <Radio className="size-4" />
          </span>
          <span className="min-w-0">
            <span className="font-display block truncate text-lg font-semibold text-slate-900 sm:text-xl">
              Hirynex
            </span>
            <span className="hidden text-[11px] text-slate-500 sm:block">AI Hiring & Workforce Ops</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-1 lg:flex">
          {links.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                title={link.tip}
                className={cn(
                  "rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active ? "bg-teal-700 text-white shadow-xs" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
                )}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <span
            title={apiOnline ? "Backend API reachable" : apiOnline === false ? "Backend API offline" : "Checking API"}
            className={cn(
              "hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium sm:inline-flex",
              apiOnline
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : apiOnline === false
                  ? "border-rose-200 bg-rose-50 text-rose-700"
                  : "border-slate-200 bg-slate-50 text-slate-500",
            )}
          >
            <span
              className={cn(
                "size-1.5 rounded-full",
                apiOnline ? "bg-emerald-500" : apiOnline === false ? "bg-rose-500" : "bg-slate-400",
              )}
            />
            {apiOnline ? "API Online" : apiOnline === false ? "API Offline" : "Checking"}
          </span>

          <TipButton
            tip="Open or close menu"
            variant="outline"
            size="icon"
            className="lg:hidden"
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X className="size-4" /> : <Menu className="size-4" />}
          </TipButton>
        </div>
      </div>

      {open ? (
        <nav className="border-t border-border bg-white px-4 py-3 lg:hidden">
          <div className="mx-auto flex max-w-6xl flex-col gap-1">
            {links.map((link) => {
              const active = pathname === link.href;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  title={link.tip}
                  onClick={() => setOpen(false)}
                  className={cn(
                    "rounded-lg px-3 py-2.5 text-sm font-medium",
                    active ? "bg-teal-50 text-teal-800" : "text-slate-600 hover:bg-slate-50",
                  )}
                >
                  {link.label}
                </Link>
              );
            })}
          </div>
        </nav>
      ) : null}
    </header>
  );
}
