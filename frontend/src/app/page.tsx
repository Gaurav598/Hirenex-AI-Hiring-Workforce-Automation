"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Circle,
  Mic2,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";
import { api, type SystemStatus } from "@/lib/api";
import { TipButton } from "@/components/tip-button";
import { LivePill, Panel } from "@/components/page-shell";

const modules = [
  {
    href: "/hiring",
    icon: Mic2,
    step: "01",
    title: "AI Hiring Assistant",
    body: "Parse JDs, bulk-import CSV candidates, manage stages/notes, and run Hunar Voice screenings.",
    tip: "Open hiring module",
  },
  {
    href: "/search",
    icon: Search,
    step: "02",
    title: "People Search & Campaigns",
    body: "Ranked talent matching with explainable match reasons, multi-channel outreach, and delivery logs.",
    tip: "Open people search",
  },
  {
    href: "/attendance",
    icon: Users,
    step: "03",
    title: "Attendance at Scale",
    body: "100 sites and 1,000 workers with city filters, landline PIN, Voice AI check-in, and CSV export.",
    tip: "Open attendance module",
  },
  {
    href: "/dashboard",
    icon: BarChart3,
    step: "04",
    title: "Executive Analytics",
    body: "Real-time pipeline funnel, call outcomes, message delivery metrics, and structured AI transcripts.",
    tip: "Open analytics dashboard",
  },
];

export default function HomePage() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [offline, setOffline] = useState(false);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.get<SystemStatus>("/api/status");
      setStatus(data);
      setOffline(false);
    } catch {
      setStatus(null);
      setOffline(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .get<SystemStatus>("/api/status")
      .then((data) => {
        if (!active) return;
        setStatus(data);
        setOffline(false);
      })
      .catch(() => {
        if (!active) return;
        setStatus(null);
        setOffline(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const checklist = [
    {
      label: "Seeded jobs & JD parsing ready",
      done: (status?.counts.jobs || 0) > 0,
      href: "/hiring",
    },
    {
      label: "Candidates sourced or imported",
      done: (status?.counts.candidates || 0) > 0,
      href: "/search",
    },
    {
      label: "Outreach campaign launched",
      done: (status?.counts.campaigns || 0) > 0,
      href: "/search",
    },
    {
      label: "Daily attendance recorded",
      done: (status?.counts.attendance_events || 0) > 0,
      href: "/attendance",
    },
  ];

  return (
    <div className="space-y-8">
      <section className="surface-card relative overflow-hidden p-6 sm:p-10">
        <div className="mb-4 flex flex-wrap gap-2">
          <LivePill live={!!status?.hunar_ok} label={status?.hunar_ok ? "Hunar Voice LIVE" : "Hunar key optional"} />
          <LivePill live={!!status?.pdl_configured} label={status?.pdl_configured ? "PDL live" : "PDL optional"} />
          <LivePill live={!!status?.apollo_configured} label={status?.apollo_configured ? "Apollo live" : "Apollo optional"} />
          <LivePill live={!!status?.twilio_configured} label={status?.twilio_configured ? "WhatsApp live" : "WhatsApp simulated"} />
          <LivePill live={!!status?.smtp_configured} label={status?.smtp_configured ? "SMTP live" : "Email simulated"} />
          <LivePill
            live={!!status?.auth_enabled && !!status?.webhook_signing_enabled}
            label={status?.auth_enabled ? "API auth ON" : "Local demo mode"}
          />
        </div>
        <p className="font-display text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl">Hirynex</p>
        <h1 className="mt-3 max-w-2xl text-base text-slate-600 sm:text-lg">
          End-to-end AI hiring, explainable people search, multi-channel outreach, and no-smartphone attendance ops — all
          from one command center.
        </h1>
        <div className="mt-6 flex flex-wrap gap-3">
          <TipButton tip="Go to AI hiring flow" size="lg" nativeButton={false} render={<Link href="/hiring" />}>
            Open AI Hiring <ArrowRight className="size-4" />
          </TipButton>
          <TipButton tip="Open analytics dashboard" size="lg" variant="outline" nativeButton={false} render={<Link href="/dashboard" />}>
            View Analytics
          </TipButton>
          <TipButton tip="Read architecture blueprint" size="lg" variant="outline" nativeButton={false} render={<Link href="/design" />}>
            <ShieldCheck className="size-4" /> Architecture
          </TipButton>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {modules.map((m) => (
          <Link
            key={m.href}
            href={m.href}
            title={m.tip}
            className="surface-card group flex flex-col justify-between p-5 transition hover:border-teal-300 hover:shadow-md"
          >
            <div>
              <div className="mb-4 flex items-center justify-between">
                <span className="flex size-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
                  <m.icon className="size-5" />
                </span>
                <span className="font-mono text-xs text-slate-400">{m.step}</span>
              </div>
              <h2 className="font-display text-xl font-semibold text-slate-900 group-hover:text-teal-800">{m.title}</h2>
              <p className="mt-2 text-sm text-slate-500">{m.body}</p>
            </div>
            <p className="mt-4 text-sm font-medium text-teal-700">Open module →</p>
          </Link>
        ))}
      </section>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel
          className="lg:col-span-2"
          title="System pulse"
          description="Live database counts and integration health."
        >
          {status ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {[
                ["Jobs", status.counts.jobs],
                ["Candidates", status.counts.candidates],
                ["Voice Calls", status.counts.calls],
                ["Campaigns", status.counts.campaigns],
                ["Sites", status.counts.sites],
                ["Workers", status.counts.workers],
              ].map(([k, v]) => (
                <div key={String(k)} className="rounded-xl border border-border bg-slate-50 px-3 py-3.5 text-center">
                  <div className="font-mono text-2xl font-semibold text-teal-700">{v}</div>
                  <div className="text-[11px] uppercase tracking-wide text-slate-500">{k}</div>
                </div>
              ))}
            </div>
          ) : offline ? (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
              <span>Backend offline — start API on :8000</span>
              <TipButton tip="Retry connecting to backend" variant="outline" size="sm" onClick={load} disabled={loading}>
                <RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} /> Retry
              </TipButton>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Connecting to backend…</p>
          )}
          {status?.hunar_error ? <p className="mt-3 text-sm text-red-600">{status.hunar_error}</p> : null}
        </Panel>

        <Panel title="Launch checklist" description="Quick walkthrough for first run.">
          <ul className="space-y-2.5">
            {checklist.map((item) => (
              <li key={item.label}>
                <Link
                  href={item.href}
                  className="flex items-center gap-2.5 rounded-xl border border-border bg-slate-50 px-3 py-2.5 text-sm transition hover:border-teal-300"
                >
                  {item.done ? (
                    <CheckCircle2 className="size-4 shrink-0 text-teal-600" />
                  ) : (
                    <Circle className="size-4 shrink-0 text-slate-400" />
                  )}
                  <span className={item.done ? "font-medium text-slate-900" : "text-slate-600"}>{item.label}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  );
}
