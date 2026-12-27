"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, ExternalLink, RefreshCw } from "lucide-react";
import { api, downloadCsv, safeExternalUrl, type VoiceCall } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { TipButton } from "@/components/tip-button";
import { PageHeader, Panel } from "@/components/page-shell";

type Dashboard = {
  pipeline: Record<string, number>;
  calls_by_status: Record<string, number>;
  messages_by_status: Record<string, number>;
  kpis: {
    total_candidates: number;
    engaged_count: number;
    conversion_rate: number;
    avg_score: number;
    total_calls: number;
    campaigns_count: number;
    total_messages: number;
    sites: number;
    workers: number;
    present_today: number;
    attendance_pct: number;
  };
  recent_calls: VoiceCall[];
  structured_answers: Array<{
    call_id: number;
    purpose: string;
    person: string;
    status: string;
    answers: Record<string, unknown>;
    recording_url?: string;
  }>;
};

function BarRow({ label, count, total, color }: { label: string; count: number; total: number; color: string }) {
  const pct = total > 0 ? Math.round((count / total) * 100) : 0;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium capitalize text-slate-700">{label.replace(/_/g, " ")}</span>
        <span className="font-mono text-slate-500">
          {count} ({pct}%)
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.max(pct, count > 0 ? 4 : 0)}%` }} />
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [purpose, setPurpose] = useState("all");
  const [offline, setOffline] = useState(false);

  const load = useCallback(async (selectedPurpose: string, silent = false) => {
    try {
      const qs = selectedPurpose === "all" ? "" : `?purpose=${encodeURIComponent(selectedPurpose)}`;
      const res = await api.get<Dashboard>(`/api/dashboard${qs}`);
      setData(res);
      setOffline(false);
    } catch (e) {
      setOffline(true);
      if (!silent) toast.error(String((e as Error).message));
    }
  }, []);

  useEffect(() => {
    let active = true;
    const qs = purpose === "all" ? "" : `?purpose=${encodeURIComponent(purpose)}`;
    const refresh = () => {
      api
        .get<Dashboard>(`/api/dashboard${qs}`)
        .then((res) => {
          if (!active) return;
          setData(res);
          setOffline(false);
        })
        .catch(() => {
          if (active) setOffline(true);
        });
    };
    refresh();
    const t = setInterval(refresh, 15000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [purpose]);

  async function exportCandidates() {
    try {
      await downloadCsv("/api/dashboard/export-candidates", "hirynex-candidates.csv");
      toast.success("Candidates CSV downloaded");
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  const kpis = data?.kpis;
  const pipelineTotal = kpis?.total_candidates || 0;
  const callsTotal = kpis?.total_calls || 0;
  const msgsTotal = kpis?.total_messages || 0;

  return (
    <div className="space-y-6">
      <PageHeader
        kicker="Conversation intelligence & operations"
        title="Executive Analytics"
        description="Live KPIs, hiring funnel, outreach delivery metrics, attendance snapshot, and structured AI call answers."
        action={
          <div className="flex flex-wrap gap-2">
            <TipButton tip="Download all candidates as CSV" variant="outline" onClick={exportCandidates}>
              <Download className="size-4" /> Export CSV
            </TipButton>
            <TipButton tip="Reload dashboard data now" variant="outline" onClick={() => void load(purpose)}>
              <RefreshCw className="size-4" /> Refresh
            </TipButton>
          </div>
        }
      />

      {offline ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          Backend unreachable — auto-retry active every 15 seconds.
        </div>
      ) : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
        {[
          ["Candidates", kpis?.total_candidates ?? "—"],
          ["Engaged+", kpis?.engaged_count ?? "—"],
          ["Conversion", kpis ? `${kpis.conversion_rate}%` : "—"],
          ["Avg Score", kpis?.avg_score ?? "—"],
          ["Campaigns", kpis?.campaigns_count ?? "—"],
          ["Attendance", kpis ? `${kpis.attendance_pct}%` : "—"],
        ].map(([label, val]) => (
          <div key={String(label)} className="surface-card p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-500">{label}</p>
            <p className="font-display mt-1 text-2xl font-semibold text-teal-700 sm:text-3xl">{val}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="Candidate pipeline" description="Distribution across hiring stages.">
          <div className="space-y-3">
            {data && Object.keys(data.pipeline).length ? (
              Object.entries(data.pipeline).map(([k, v]) => (
                <BarRow key={k} label={k} count={v} total={pipelineTotal} color="bg-teal-600" />
              ))
            ) : (
              <p className="text-sm text-slate-500">No candidates yet.</p>
            )}
          </div>
        </Panel>

        <Panel title="Call outcomes" description={`${callsTotal} voice calls logged.`}>
          <div className="space-y-3">
            {data && Object.keys(data.calls_by_status).length ? (
              Object.entries(data.calls_by_status).map(([k, v]) => (
                <BarRow key={k} label={k} count={v} total={callsTotal} color="bg-sky-600" />
              ))
            ) : (
              <p className="text-sm text-slate-500">No voice calls yet.</p>
            )}
          </div>
        </Panel>

        <Panel title="Outreach delivery" description={`${msgsTotal} WhatsApp/Email messages logged.`}>
          <div className="space-y-3">
            {data && Object.keys(data.messages_by_status).length ? (
              Object.entries(data.messages_by_status).map(([k, v]) => (
                <BarRow
                  key={k}
                  label={k}
                  count={v}
                  total={msgsTotal}
                  color={k === "failed" ? "bg-rose-500" : k === "sent" ? "bg-emerald-600" : "bg-amber-500"}
                />
              ))
            ) : (
              <p className="text-sm text-slate-500">No outreach messages yet.</p>
            )}
          </div>
        </Panel>
      </div>

      <Panel
        title="Structured call answers"
        description="Filtered structured JSON captured from completed Hunar voice calls."
      >
        <div className="mb-4 flex flex-wrap gap-2">
          {(["all", "screening", "outreach", "attendance"] as const).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPurpose(p)}
              className={`rounded-full border px-3 py-1 text-xs font-medium capitalize ${
                purpose === p ? "border-teal-700 bg-teal-700 text-white" : "border-border bg-white text-slate-600"
              }`}
            >
              {p}
            </button>
          ))}
        </div>

        <div className="space-y-3">
          {data?.structured_answers.map((row) => {
            const safeRecording = safeExternalUrl(row.recording_url);
            return (
              <div key={row.call_id} className="rounded-xl border border-border bg-slate-50 p-3 sm:p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium text-slate-900">{row.person}</p>
                    <Badge>{row.purpose}</Badge>
                    <Badge variant="outline">{row.status}</Badge>
                  </div>
                  {safeRecording ? (
                    <a
                      className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 underline"
                      href={safeRecording}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <ExternalLink className="size-3.5" /> Recording
                    </a>
                  ) : null}
                </div>
                <pre className="mt-3 overflow-auto rounded-lg border border-border bg-white p-3 font-mono text-xs text-slate-700">
                  {JSON.stringify(row.answers, null, 2)}
                </pre>
              </div>
            );
          })}
          {!data?.structured_answers.length ? (
            <p className="text-sm text-slate-500">No structured answers yet for this filter.</p>
          ) : null}
        </div>
      </Panel>

      <Panel title="Recent calls">
        <div className="divide-y divide-border">
          {(data?.recent_calls || []).map((c) => (
            <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
              <span className="text-slate-700">
                <span className="font-mono text-slate-400">#{c.id}</span> {c.callee_name} · {c.purpose}
              </span>
              <Badge variant={c.status === "FAILED" ? "destructive" : "outline"}>{c.status}</Badge>
            </div>
          ))}
          {!data?.recent_calls.length ? <p className="text-sm text-slate-500">No calls recorded yet.</p> : null}
        </div>
      </Panel>
    </div>
  );
}
