"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, Search } from "lucide-react";
import { api, downloadCsv, type Site, type Worker } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { TipButton } from "@/components/tip-button";
import { Field, LivePill, PageHeader, Panel } from "@/components/page-shell";

type Summary = {
  sites: number;
  workers: number;
  marked_today: number;
  present_today: number;
  needs_review_today: number;
  missing_today: number;
  attendance_pct: number;
  by_method: Record<string, number>;
  by_status: Record<string, number>;
  cities: string[];
};

type SiteDetail = Site & {
  workers: Worker[];
  recent_events: Array<{
    id: number;
    method: string;
    status: string;
    identity_verified?: string;
    notes: string;
    worker?: Worker | null;
  }>;
};

export default function AttendancePage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [sites, setSites] = useState<Site[]>([]);
  const [selected, setSelected] = useState<SiteDetail | null>(null);

  const [siteQuery, setSiteQuery] = useState("");
  const [cityFilter, setCityFilter] = useState("");

  const [code, setCode] = useState("");
  const [pin, setPin] = useState("");
  const [statusChoice, setStatusChoice] = useState<"present" | "late" | "absent" | "leave">("present");
  const [notes, setNotes] = useState("");
  const [voicePhoneOverride, setVoicePhoneOverride] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (q: string, city: string) => {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (city) params.set("city", city);
    const qs = params.toString() ? `?${params.toString()}` : "";
    const [s, list] = await Promise.all([
      api.get<Summary>("/api/attendance/summary"),
      api.get<Site[]>(`/api/attendance/sites${qs}`),
    ]);
    setSummary(s);
    setSites(list);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      void load(siteQuery, cityFilter).catch((e) => toast.error(String((e as Error).message)));
    }, 150);
    return () => clearTimeout(timer);
  }, [siteQuery, cityFilter, load]);

  async function openSite(id: number) {
    try {
      setSelected(await api.get<SiteDetail>(`/api/attendance/sites/${id}`));
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  async function markLandline() {
    if (!code.trim() || !pin.trim()) return toast.error("Employee code and spoken PIN required");
    setBusy(true);
    try {
      await api.post("/api/attendance/mark", {
        employee_code: code.trim(),
        spoken_pin: pin.trim(),
        method: "landline_ivr",
        status: statusChoice,
        notes,
      });
      toast.success(`Marked ${code.trim().toUpperCase()} as ${statusChoice}`);
      setCode("");
      setPin("");
      setNotes("");
      await load(siteQuery, cityFilter);
      if (selected) await openSite(selected.id);
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function ensureAttendanceAgent() {
    const agents = await api.get<Array<{ id: number; kind: string }>>("/api/agents");
    const existing = agents.find((a) => a.kind === "attendance");
    if (existing) return existing;
    return api.post<{ id: number }>("/api/agents", {
      kind: "attendance",
      language: "HINDI",
      voice_persona: "MIRA",
    });
  }

  async function voiceCheckin(worker: Worker) {
    setBusy(true);
    try {
      const agent = await ensureAttendanceAgent();
      await api.post("/api/attendance/voice-checkin", {
        worker_id: worker.id,
        agent_id: agent.id,
        mobile_number: voicePhoneOverride.trim() || undefined,
      });
      toast.success(`Live Voice AI check-in started for ${worker.name}`);
      await load(siteQuery, cityFilter);
      if (selected) await openSite(selected.id);
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function exportCsv() {
    try {
      await downloadCsv(
        selected ? `/api/attendance/export?site_id=${selected.id}` : "/api/attendance/export",
        "attendance.csv",
      );
      toast.success("Attendance CSV downloaded");
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        kicker="Module 03 · No smartphones"
        title="Attendance without apps"
        description="100 sites and 1,000 workers with distinct daily tracking, city filters, PIN verification, and CSV export."
        action={
          <div className="flex flex-wrap gap-2">
            <TipButton tip="Download today's attendance CSV" variant="outline" size="sm" onClick={exportCsv}>
              <Download className="size-3.5" /> {selected ? `Export ${selected.code}` : "Export CSV"}
            </TipButton>
            <LivePill live={(summary?.sites || 0) === 100} label={`${summary?.sites ?? 0} sites ready`} />
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        {[
          ["Sites", summary?.sites],
          ["Workers", summary?.workers],
          ["Present (unique)", summary?.present_today],
          ["Needs review", summary?.needs_review_today],
          ["Missing", summary?.missing_today],
        ].map(([label, value]) => (
          <div key={String(label)} className="surface-card p-4">
            <p className="text-[11px] uppercase tracking-wide text-slate-500">{label}</p>
            <p className="font-display mt-1 text-3xl font-semibold text-teal-700">{value ?? "—"}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2 lg:items-start">
        <Panel title="Landline / IVR mark" description="Try E0001 with PIN 1000. Distinct worker counting prevents duplicates.">
          <div className="form-grid">
            <div className="form-grid-2">
              <Field label="Employee code">
                <Input className="h-10" value={code} onChange={(e) => setCode(e.target.value)} placeholder="E0001" />
              </Field>
              <Field label="Spoken PIN">
                <Input className="h-10" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="1000" />
              </Field>
            </div>
            <div className="form-grid-2">
              <Field label="Status">
                <select
                  className="field-control"
                  value={statusChoice}
                  onChange={(e) => setStatusChoice(e.target.value as "present" | "late" | "absent" | "leave")}
                >
                  <option value="present">Present</option>
                  <option value="late">Late</option>
                  <option value="absent">Absent</option>
                  <option value="leave">Leave</option>
                </select>
              </Field>
              <Field label="Notes (optional)">
                <Input className="h-10" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Shift remark" />
              </Field>
            </div>
            <TipButton tip="Mark this worker's attendance for today" disabled={busy} onClick={markLandline}>
              Record attendance
            </TipButton>
          </div>
        </Panel>

        <Panel title="Today's breakdown" description={`Overall attendance: ${summary?.attendance_pct ?? 0}%`}>
          <div className="space-y-4">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By method</p>
              <div className="flex flex-wrap gap-2">
                {summary && Object.keys(summary.by_method).length ? (
                  Object.entries(summary.by_method).map(([k, v]) => (
                    <Badge key={k} variant="outline">
                      {k}: {v}
                    </Badge>
                  ))
                ) : (
                  <p className="text-sm text-slate-500">No check-ins recorded today.</p>
                )}
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By status (unique workers)</p>
              <div className="flex flex-wrap gap-2">
                {summary && Object.keys(summary.by_status).length ? (
                  Object.entries(summary.by_status).map(([k, v]) => (
                    <Badge key={k} variant={k === "needs_review" ? "destructive" : "secondary"}>
                      {k}: {v}
                    </Badge>
                  ))
                ) : (
                  <p className="text-sm text-slate-500">—</p>
                )}
              </div>
            </div>
          </div>
        </Panel>
      </div>

      <Panel title={`Locations (${sites.length})`} description="Search by site code or city, then click any row to inspect workers.">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-3 left-3 size-4 text-slate-400" />
            <Input
              className="h-10 pl-9"
              placeholder="Search site code, name, or city…"
              value={siteQuery}
              onChange={(e) => setSiteQuery(e.target.value)}
            />
          </div>
          <select className="field-control sm:w-52" value={cityFilter} onChange={(e) => setCityFilter(e.target.value)}>
            <option value="">All cities</option>
            {(summary?.cities || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div className="max-h-80 overflow-auto rounded-xl border border-border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code</TableHead>
                <TableHead>Name</TableHead>
                <TableHead>City</TableHead>
                <TableHead>Present</TableHead>
                <TableHead className="w-40">Attendance</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sites.map((s) => {
                const pct = s.attendance_pct ?? 0;
                return (
                  <TableRow
                    key={s.id}
                    className={`cursor-pointer hover:bg-teal-50 ${selected?.id === s.id ? "bg-teal-50/70" : ""}`}
                    title={`Open ${s.name}`}
                    onClick={() => openSite(s.id)}
                  >
                    <TableCell className="font-mono text-teal-700">{s.code}</TableCell>
                    <TableCell>{s.name}</TableCell>
                    <TableCell>{s.city}</TableCell>
                    <TableCell className="font-mono text-xs">
                      {s.present ?? 0}/{s.headcount ?? 0}
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200">
                          <div className="h-full rounded-full bg-teal-600" style={{ width: `${Math.min(pct, 100)}%` }} />
                        </div>
                        <span className="font-mono text-xs text-slate-600">{pct}%</span>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      </Panel>

      {selected ? (
        <Panel
          title={`${selected.code} · ${selected.name} (${selected.present ?? 0}/${selected.headcount ?? 0})`}
          description={`Landline ${selected.landline} · Supervisor ${selected.supervisor_name}`}
        >
          <div className="mb-4 max-w-md">
            <Field label="Real mobile override for Voice AI test (optional)">
              <Input
                className="h-9 text-xs"
                value={voicePhoneOverride}
                onChange={(e) => setVoicePhoneOverride(e.target.value)}
                placeholder="+9198XXXXXXXX (required because demo landlines are blocked)"
              />
            </Field>
          </div>
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Shift</TableHead>
                  <TableHead>Demo PIN</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {selected.workers.map((w) => (
                  <TableRow key={w.id}>
                    <TableCell className="font-mono">{w.employee_code}</TableCell>
                    <TableCell>{w.name}</TableCell>
                    <TableCell>{w.shift}</TableCell>
                    <TableCell className="font-mono">{w.spoken_pin}</TableCell>
                    <TableCell className="text-right">
                      <TipButton
                        tip={
                          voicePhoneOverride.trim()
                            ? "Start Hunar voice check-in on override number"
                            : "Enter a mobile override above (demo landlines are blocked)"
                        }
                        size="sm"
                        disabled={busy || !voicePhoneOverride.trim()}
                        onClick={() => voiceCheckin(w)}
                      >
                        Voice check-in
                      </TipButton>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <div className="mt-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">Recent events</h3>
            {selected.recent_events.length ? (
              selected.recent_events.map((e) => (
                <div key={e.id} className="flex flex-wrap items-center gap-2 border-b border-border py-1.5 text-sm text-slate-700">
                  <span>{e.worker?.name}</span>
                  <span className="text-xs text-slate-500">· {e.method}</span>
                  <Badge variant={e.status === "needs_review" ? "destructive" : "outline"}>{e.status}</Badge>
                  {e.identity_verified && e.identity_verified !== "unknown" ? (
                    <Badge variant="secondary">verified: {e.identity_verified}</Badge>
                  ) : null}
                  {e.notes ? <span className="text-xs text-slate-500">({e.notes})</span> : null}
                </div>
              ))
            ) : (
              <p className="text-sm text-slate-500">No events yet for this site.</p>
            )}
          </div>
        </Panel>
      ) : null}
    </div>
  );
}
