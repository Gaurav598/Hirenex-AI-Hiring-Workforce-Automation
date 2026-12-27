import { CheckCircle2, Lock, ShieldAlert } from "lucide-react";
import { PageHeader, Panel } from "@/components/page-shell";

const channels = [
  {
    channel: "Shared Landline + Voice AI",
    device: "Any desk phone",
    connectivity: "PSTN only",
    status: "Implemented (Hunar key optional)",
    notes: "Primary check-in; spoken PIN verified and identity_verified checked before marking present.",
  },
  {
    channel: "Landline / IVR PIN Form",
    device: "Web / IVR webhook",
    connectivity: "Low-bandwidth HTTP",
    status: "Live in prototype",
    notes: "Requires spoken PIN for landline_ivr; idempotent hunar_call_id deduplication prevents double counts.",
  },
  {
    channel: "RFID Gate Reader",
    device: "Passive badge",
    connectivity: "Edge buffer + sync",
    status: "Schema & method supported",
    notes: "POST /api/attendance/mark accepts method='rfid' for future hardware adapter.",
  },
  {
    channel: "Supervisor SMS / USSD",
    device: "Feature phone",
    connectivity: "2G GSM",
    status: "Design proposal",
    notes: "Fallback channel when landline is busy or power is out.",
  },
];

const hardening = [
  { done: true, label: "Optional API token auth (API_AUTH_TOKEN) via Bearer / X-API-Key" },
  { done: true, label: "HMAC-SHA256 webhook signature verification (HUNAR_WEBHOOK_SECRET)" },
  { done: true, label: "Demo candidate & demo landline guards blocking accidental live calls" },
  { done: true, label: "CSV formula-injection sanitization & http(s) URL allowlisting" },
  { done: true, label: "SQLite WAL + foreign keys + additive startup schema upgrades" },
  { done: true, label: "Request ID + security headers (nosniff, X-Frame-Options, Referrer-Policy)" },
  { done: false, label: "Production Postgres + Alembic migrations & multi-tenant RBAC" },
  { done: false, label: "Background queue (Redis/Celery) for high-volume voice campaigns" },
];

export default function DesignPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        kicker="Workforce architecture & hardening"
        title="Attendance without smartphones"
        description="Reference blueprint for tracking 1,000+ workers across 100 sites without smartphones, plus production security status."
      />

      <Panel title="Operating model" description="Layered fallbacks ensure payroll never stops.">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs uppercase tracking-wide text-slate-500">
                <th className="py-2.5 pr-4">Channel</th>
                <th className="py-2.5 pr-4">Device</th>
                <th className="py-2.5 pr-4">Network</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {channels.map((row) => (
                <tr key={row.channel}>
                  <td className="py-3 pr-4 font-medium text-slate-900">{row.channel}</td>
                  <td className="py-3 pr-4 text-slate-600">{row.device}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">{row.connectivity}</td>
                  <td className="py-3 pr-4 text-xs font-medium text-teal-800">{row.status}</td>
                  <td className="py-3 text-slate-500">{row.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Signal flow">
          <pre className="overflow-auto rounded-xl border border-border bg-slate-50 p-4 font-mono text-xs leading-6 text-slate-700 sm:text-sm">{`Worker arrives at site
  → Landline / IVR PIN OR Voice AI (Mira)
  → Identity check (spoken PIN / identity_verified)
      ├─ verified   → present / late / leave
      └─ mismatch   → needs_review (supervisor alert)
  → Idempotent ledger (unique hunar_call_id)
  → Distinct worker count per site (no double counts)
  → Daily CSV export → Payroll`}</pre>
        </Panel>

        <Panel title="Production hardening status" description="Built-in safeguards vs next production milestones.">
          <ul className="space-y-2.5 text-sm">
            {hardening.map((item) => (
              <li key={item.label} className="flex items-start gap-2.5">
                {item.done ? (
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-teal-600" />
                ) : (
                  <ShieldAlert className="mt-0.5 size-4 shrink-0 text-amber-500" />
                )}
                <span className={item.done ? "text-slate-700" : "text-slate-500"}>{item.label}</span>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs text-teal-900">
            <Lock className="size-3.5 shrink-0" />
            Set API_AUTH_TOKEN and HUNAR_WEBHOOK_SECRET in .env before exposing this app publicly.
          </div>
        </Panel>
      </div>
    </div>
  );
}
