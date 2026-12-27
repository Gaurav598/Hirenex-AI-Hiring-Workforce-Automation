"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { ExternalLink, PhoneCall, RefreshCw, Search, Trash2, Upload } from "lucide-react";
import { api, safeExternalUrl, type Agent, type Candidate, type Job, type VoiceCall } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { TipButton } from "@/components/tip-button";
import { Field, LivePill, PageHeader, Panel } from "@/components/page-shell";

const ACTIVE_CALL = new Set(["NOT_STARTED", "SCHEDULED", "INITIATED", "RINGING", "IN_PROGRESS"]);
const STAGES = [
  "new",
  "sourced",
  "calling",
  "on_call",
  "contacted",
  "engaged",
  "shortlisted",
  "hired",
  "no_answer",
  "not_interested",
  "rejected",
  "opted_out",
];

function callStatusLabel(status: string) {
  const map: Record<string, string> = {
    NOT_STARTED: "Queued — waiting to dial",
    SCHEDULED: "Scheduled — will dial soon",
    INITIATED: "Dialing candidate…",
    RINGING: "Ringing — waiting for answer",
    IN_PROGRESS: "On call — conversation live",
    COMPLETED: "Completed",
    NOT_CONNECTED: "Not connected",
    CANCELLED: "Cancelled",
    FAILED: "Failed",
  };
  return map[status] || status;
}

function parseCsvCandidates(raw: string) {
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  const rows: Array<{ full_name: string; phone: string; email: string; location: string; headline: string }> = [];
  for (let i = 0; i < lines.length; i++) {
    const parts = lines[i].split(",").map((p) => p.trim());
    if (i === 0 && parts[0]?.toLowerCase() === "name") continue;
    const [full_name, phone = "", email = "", location = "", headline = ""] = parts;
    if (full_name) rows.push({ full_name, phone, email, location, headline });
  }
  return rows;
}

export default function HiringPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [calls, setCalls] = useState<VoiceCall[]>([]);

  const [title, setTitle] = useState("Warehouse Associate");
  const [company, setCompany] = useState("Northline Logistics");
  const [location, setLocation] = useState("Bengaluru");
  const [description, setDescription] = useState(
    "We are hiring Warehouse Associates in Bengaluru. Hindi + English, inventory experience, night shifts OK. 1+ years preferred.",
  );

  const [candName, setCandName] = useState("");
  const [candPhone, setCandPhone] = useState("");
  const [candEmail, setCandEmail] = useState("");
  const [jobId, setJobId] = useState<number | "">("");
  const [agentId, setAgentId] = useState<number | "">("");

  const [searchQ, setSearchQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [showBulk, setShowBulk] = useState(false);
  const [bulkText, setBulkText] = useState(
    "name,phone,email,location,headline\nRahul Verma,+919876543210,rahul@example.com,Bengaluru,Warehouse Associate\nAnjali Nair,+919876501234,anjali@example.com,Pune,Picker Packer",
  );
  const [editingNoteId, setEditingNoteId] = useState<number | null>(null);
  const [noteDraft, setNoteDraft] = useState("");

  const [busy, setBusy] = useState(false);
  const [activeBanner, setActiveBanner] = useState<string | null>(null);
  const [liveSyncing, setLiveSyncing] = useState(false);
  const syncingRef = useRef(false);

  const loadLists = useCallback(async () => {
    const [j, a, c, callsRes] = await Promise.all([
      api.get<Job[]>("/api/jobs"),
      api.get<Agent[]>("/api/agents"),
      api.get<Candidate[]>("/api/candidates"),
      api.get<VoiceCall[]>("/api/calls?purpose=screening"),
    ]);
    setJobs(j);
    setAgents(a.filter((x) => x.kind === "screening" || x.kind === "custom"));
    setCandidates(c);
    setCalls(callsRes);
    setJobId((cur) => cur || j[0]?.id || "");
    const screening = a.find((x) => x.kind === "screening");
    setAgentId((cur) => cur || screening?.id || "");
    return callsRes;
  }, []);

  const syncLive = useCallback(async () => {
    if (syncingRef.current) return;
    syncingRef.current = true;
    setLiveSyncing(true);
    try {
      const res = await api.post<{ synced: number; failed: number }>("/api/calls/sync-open?purpose=screening");
      const callsRes = await loadLists();
      const open = callsRes.find((c) => ACTIVE_CALL.has(c.status));
      if (open) {
        setActiveBanner(
          `Call placed to ${open.callee_name}. Status: ${callStatusLabel(open.status)}. Please wait for the candidate to accept.`,
        );
      } else {
        setActiveBanner(null);
      }
      if (res.failed > 0) {
        toast.warning(`Synced ${res.synced} calls (${res.failed} failed — check Hunar key)`);
      }
    } catch {
      // silent during background poll
    } finally {
      syncingRef.current = false;
      setLiveSyncing(false);
    }
  }, [loadLists]);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<Job[]>("/api/jobs"),
      api.get<Agent[]>("/api/agents"),
      api.get<Candidate[]>("/api/candidates"),
      api.get<VoiceCall[]>("/api/calls?purpose=screening"),
    ])
      .then(([j, a, c, callsRes]) => {
        if (!active) return;
        setJobs(j);
        setAgents(a.filter((x) => x.kind === "screening" || x.kind === "custom"));
        setCandidates(c);
        setCalls(callsRes);
        setJobId((cur) => cur || j[0]?.id || "");
        const screening = a.find((x) => x.kind === "screening");
        setAgentId((cur) => cur || screening?.id || "");
      })
      .catch((e) => {
        if (active) toast.error(String((e as Error).message));
      });
    return () => {
      active = false;
    };
  }, []);

  const hasOpenCall = useMemo(() => calls.some((c) => ACTIVE_CALL.has(c.status)), [calls]);

  useEffect(() => {
    if (!hasOpenCall) return;
    const t = setInterval(() => {
      void syncLive();
    }, 4000);
    return () => clearInterval(t);
  }, [hasOpenCall, syncLive]);

  const latestActive = useMemo(() => calls.find((c) => ACTIVE_CALL.has(c.status)), [calls]);

  const filteredCandidates = useMemo(() => {
    const q = searchQ.trim().toLowerCase();
    return candidates.filter((c) => {
      if (statusFilter !== "all" && c.status !== statusFilter) return false;
      if (!q) return true;
      return (
        c.full_name.toLowerCase().includes(q) ||
        c.phone.toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q) ||
        c.location.toLowerCase().includes(q) ||
        c.headline.toLowerCase().includes(q)
      );
    });
  }, [candidates, searchQ, statusFilter]);

  async function createJob() {
    if (!title.trim() || !description.trim()) return toast.error("Title and description required");
    setBusy(true);
    try {
      const created = await api.post<Job>("/api/jobs", { title, company, location, description });
      toast.success(`Job "${created.title}" saved & parsed`);
      setJobId(created.id);
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function deleteJob(id: number, jobTitle: string) {
    setBusy(true);
    try {
      await api.del(`/api/jobs/${id}`);
      toast.success(`Deleted job "${jobTitle}"`);
      if (jobId === id) setJobId("");
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function createAgent() {
    setBusy(true);
    try {
      await api.post("/api/agents", { kind: "screening", language: "ENGLISH", voice_persona: "NEHA" });
      toast.success("Live Hunar screening agent created");
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function addCandidate() {
    if (!candName.trim() || !candPhone.trim()) return toast.error("Name and phone required");
    setBusy(true);
    try {
      await api.post("/api/candidates", {
        full_name: candName.trim(),
        phone: candPhone.trim(),
        email: candEmail.trim(),
        job_id: jobId || null,
        source: "manual",
        status: "new",
      });
      toast.success("Candidate added");
      setCandName("");
      setCandPhone("");
      setCandEmail("");
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function importBulkCsv() {
    const parsed = parseCsvCandidates(bulkText);
    if (!parsed.length) return toast.error("No valid rows found");
    setBusy(true);
    try {
      const res = await api.post<{ created_count: number; skipped_duplicates: number; errors: unknown[] }>(
        "/api/candidates/bulk",
        { job_id: jobId || null, candidates: parsed },
      );
      toast.success(`Imported ${res.created_count} (${res.skipped_duplicates} duplicates skipped)`);
      setShowBulk(false);
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function updateStage(id: number, status: string) {
    try {
      await api.patch(`/api/candidates/${id}`, { status });
      toast.success(`Updated stage → ${status.replace("_", " ")}`);
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  async function saveNote(id: number) {
    try {
      await api.patch(`/api/candidates/${id}`, { notes: noteDraft });
      setEditingNoteId(null);
      toast.success("Notes saved");
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  async function deleteCandidate(id: number, name: string) {
    try {
      await api.del(`/api/candidates/${id}`);
      toast.success(`Removed ${name}`);
      await loadLists();
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  async function screenCandidate(c: Candidate) {
    if (!agentId) return toast.error("Create / select a screening agent first");
    if (c.source === "demo") return toast.error("Demo candidates cannot receive live calls");
    setBusy(true);
    try {
      await api.post<VoiceCall>("/api/calls", {
        agent_id: agentId,
        callee_name: c.full_name,
        mobile_number: c.phone,
        candidate_id: c.id,
        job_id: c.job_id || jobId || null,
        purpose: "screening",
      });
      setActiveBanner(
        `Call placed to ${c.full_name} (${c.phone}). Please wait while the candidate's phone rings and they accept.`,
      );
      toast.success("Call placed — waiting for answer");
      await loadLists();
      setTimeout(() => void syncLive(), 1500);
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function refreshCall(id: number) {
    try {
      await api.post(`/api/calls/${id}/refresh`);
      await loadLists();
      toast.success("Status updated from Hunar");
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        kicker="Module 01 · Live Hunar Voice"
        title="AI Hiring Assistant"
        description="Create & parse jobs, manage candidate stages/notes, bulk-import CSV, and run Voice AI screenings."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <LivePill live={!!latestActive || liveSyncing} label={latestActive ? "Live call in progress" : "Idle"} />
            <TipButton tip="Pull latest statuses from Hunar now" variant="outline" size="sm" onClick={() => void syncLive()}>
              <RefreshCw className={`size-3.5 ${liveSyncing ? "animate-spin" : ""}`} /> Sync live
            </TipButton>
          </div>
        }
      />

      {(activeBanner || latestActive) && (
        <div className="flex gap-3 rounded-2xl border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900">
          <PhoneCall className="mt-0.5 size-5 shrink-0 text-teal-700" />
          <div>
            <p className="font-semibold">Call placed — please wait</p>
            <p className="mt-0.5 text-teal-800">
              {activeBanner ||
                `Calling ${latestActive?.callee_name}. ${callStatusLabel(latestActive?.status || "")}. Ask the candidate to accept the call.`}
            </p>
            {latestActive ? (
              <p className="mt-1 font-mono text-xs text-teal-700">
                Live status: {latestActive.status} · auto-updates every 4s
              </p>
            ) : null}
          </div>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-2 lg:items-start">
        <Panel title="Create job" description="JD is automatically parsed for skills, languages, shift, and city.">
          <div className="form-grid">
            <Field label="Job title">
              <Input className="h-10" value={title} onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <div className="form-grid-2">
              <Field label="Company">
                <Input className="h-10" value={company} onChange={(e) => setCompany(e.target.value)} />
              </Field>
              <Field label="Location">
                <Input className="h-10" value={location} onChange={(e) => setLocation(e.target.value)} />
              </Field>
            </div>
            <Field label="Job description">
              <Textarea className="min-h-[110px]" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
            </Field>
            <TipButton tip="Save and parse this job description" disabled={busy} onClick={createJob}>
              Save & parse job
            </TipButton>
          </div>
        </Panel>

        <Panel title="Agent + candidate" description="Add consented candidates individually or via bulk CSV paste.">
          <div className="form-grid">
            <div className="flex flex-wrap gap-2">
              <TipButton tip="Create a live screening agent on Hunar" disabled={busy} onClick={createAgent}>
                Create screening agent on Hunar
              </TipButton>
              <TipButton tip="Paste CSV rows to import multiple candidates" variant="outline" onClick={() => setShowBulk((v) => !v)}>
                <Upload className="size-3.5" /> {showBulk ? "Close CSV import" : "Bulk CSV import"}
              </TipButton>
            </div>
            {agents.length ? (
              <div className="flex flex-wrap gap-2">
                {agents.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    title={`Select agent ${a.name}`}
                    onClick={() => setAgentId(a.id)}
                    className={`rounded-full border px-3 py-1 text-xs font-medium ${
                      agentId === a.id ? "border-teal-700 bg-teal-700 text-white" : "border-border bg-white text-slate-600"
                    }`}
                  >
                    #{a.id} {a.name}
                  </button>
                ))}
              </div>
            ) : null}

            <Field label="Target job">
              <select className="field-control" value={jobId} onChange={(e) => setJobId(e.target.value ? Number(e.target.value) : "")}>
                <option value="">None</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title} · {j.location} ({j.candidate_count ?? 0})
                  </option>
                ))}
              </select>
            </Field>

            {showBulk ? (
              <div className="space-y-2 rounded-xl border border-teal-200 bg-teal-50/50 p-3">
                <p className="text-xs font-medium text-teal-900">Format: name,phone,email,location,headline</p>
                <Textarea className="font-mono text-xs" rows={4} value={bulkText} onChange={(e) => setBulkText(e.target.value)} />
                <TipButton tip="Import CSV candidates with deduplication" size="sm" disabled={busy} onClick={importBulkCsv}>
                  Import rows
                </TipButton>
              </div>
            ) : (
              <>
                <div className="form-grid-2">
                  <Field label="Candidate name">
                    <Input className="h-10" value={candName} onChange={(e) => setCandName(e.target.value)} placeholder="Full name" />
                  </Field>
                  <Field label="Mobile (auto-normalizes 10 digits)">
                    <Input className="h-10" value={candPhone} onChange={(e) => setCandPhone(e.target.value)} placeholder="9876543210" />
                  </Field>
                </div>
                <Field label="Email (optional)">
                  <Input className="h-10" value={candEmail} onChange={(e) => setCandEmail(e.target.value)} placeholder="name@example.com" />
                </Field>
                <TipButton tip="Add candidate to selected job" disabled={busy} variant="secondary" onClick={addCandidate}>
                  Add candidate
                </TipButton>
              </>
            )}
          </div>
        </Panel>
      </div>

      <Panel title={`Open jobs (${jobs.length})`} description="Parsed JD signals extracted automatically from description.">
        <div className="grid gap-3 md:grid-cols-2">
          {jobs.map((j) => (
            <div
              key={j.id}
              className={`rounded-xl border p-4 transition ${
                jobId === j.id ? "border-teal-400 bg-teal-50/40" : "border-border bg-slate-50"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <button type="button" className="text-left" onClick={() => setJobId(j.id)}>
                  <p className="font-semibold text-slate-900">{j.title}</p>
                  <p className="text-xs text-slate-500">
                    {j.company} · {j.location || "Remote"} · {j.candidate_count ?? 0} candidates
                  </p>
                </button>
                <TipButton tip="Delete this job" size="icon" variant="ghost" disabled={busy} onClick={() => deleteJob(j.id, j.title)}>
                  <Trash2 className="size-3.5 text-slate-500" />
                </TipButton>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {j.parsed?.min_years ? <Badge variant="outline">{j.parsed.min_years}+ yrs</Badge> : null}
                {j.parsed?.shift ? <Badge variant="outline">{j.parsed.shift}</Badge> : null}
                {(j.parsed?.skills || []).map((s) => (
                  <Badge key={s} variant="secondary" className="capitalize">
                    {s}
                  </Badge>
                ))}
                {(j.parsed?.languages || []).map((l) => (
                  <Badge key={l} variant="outline" className="capitalize">
                    {l}
                  </Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <Panel
        title={`Candidates (${filteredCandidates.length})`}
        description="Update pipeline stages, add recruiter notes, or launch Voice AI screening."
      >
        <div className="mb-4 flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-3 left-3 size-4 text-slate-400" />
            <Input
              className="h-10 pl-9"
              placeholder="Search name, phone, email, city…"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
            />
          </div>
          <select className="field-control sm:w-48" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="all">All stages</option>
            {STAGES.map((st) => (
              <option key={st} value={st}>
                {st.replace("_", " ")}
              </option>
            ))}
          </select>
        </div>

        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Candidate</TableHead>
                <TableHead>Contact</TableHead>
                <TableHead>Stage</TableHead>
                <TableHead>Notes</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredCandidates.map((c) => {
                const isDemo = c.source === "demo";
                return (
                  <TableRow key={c.id}>
                    <TableCell>
                      <div className="flex items-center gap-2 font-medium">
                        {c.full_name}
                        <Badge variant="outline" className="text-[10px]">
                          {c.source}
                        </Badge>
                      </div>
                      <div className="text-xs text-slate-500">{c.headline || c.location}</div>
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      <div>{c.phone || "—"}</div>
                      <div className="text-slate-500">{c.email}</div>
                    </TableCell>
                    <TableCell>
                      <select
                        className="h-8 rounded-lg border border-border bg-white px-2 text-xs font-medium capitalize"
                        value={c.status}
                        onChange={(e) => updateStage(c.id, e.target.value)}
                      >
                        {STAGES.map((st) => (
                          <option key={st} value={st}>
                            {st.replace("_", " ")}
                          </option>
                        ))}
                      </select>
                    </TableCell>
                    <TableCell className="max-w-[200px]">
                      {editingNoteId === c.id ? (
                        <div className="flex gap-1">
                          <Input
                            className="h-8 text-xs"
                            value={noteDraft}
                            onChange={(e) => setNoteDraft(e.target.value)}
                            placeholder="Recruiter note…"
                          />
                          <TipButton tip="Save note" size="sm" onClick={() => saveNote(c.id)}>
                            Save
                          </TipButton>
                        </div>
                      ) : (
                        <button
                          type="button"
                          className="text-left text-xs text-slate-600 underline-offset-2 hover:text-teal-700 hover:underline"
                          onClick={() => {
                            setEditingNoteId(c.id);
                            setNoteDraft(c.notes || "");
                          }}
                        >
                          {c.notes || "+ Add note"}
                        </button>
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <TipButton
                          tip={isDemo ? "Demo records are blocked from live calls" : "Call this candidate with Voice AI"}
                          size="sm"
                          disabled={busy || !c.phone || isDemo || c.status === "opted_out"}
                          onClick={() => screenCandidate(c)}
                        >
                          Screen
                        </TipButton>
                        <TipButton
                          tip="Remove candidate"
                          size="icon"
                          variant="ghost"
                          onClick={() => deleteCandidate(c.id, c.full_name)}
                        >
                          <Trash2 className="size-3.5 text-slate-500" />
                        </TipButton>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
        {!filteredCandidates.length ? (
          <p className="mt-3 text-sm text-slate-500">No candidates match this filter yet.</p>
        ) : null}
      </Panel>

      <Panel title="Screening calls" description="Live Hunar statuses: queued → ringing → on call → completed.">
        <div className="space-y-3">
          {calls.map((call) => {
            const safeRecording = safeExternalUrl(call.recording_url);
            return (
              <div
                key={call.id}
                className={`rounded-xl border p-3 sm:p-4 ${
                  ACTIVE_CALL.has(call.status) ? "border-teal-300 bg-teal-50" : "border-border bg-slate-50"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-slate-900">
                      {call.callee_name}{" "}
                      <Badge variant={ACTIVE_CALL.has(call.status) ? "default" : "outline"}>{call.status}</Badge>
                    </p>
                    <p className="mt-1 text-sm text-slate-600">{callStatusLabel(call.status)}</p>
                    <p className="font-mono text-xs text-slate-500">{call.mobile_number}</p>
                    {call.error_detail ? <p className="mt-1 text-xs text-rose-600">{call.error_detail}</p> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    {safeRecording ? (
                      <a
                        className="inline-flex items-center gap-1 rounded-lg border border-border bg-white px-2.5 py-1.5 text-xs font-medium text-teal-700 hover:bg-teal-50"
                        href={safeRecording}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <ExternalLink className="size-3.5" /> Recording
                      </a>
                    ) : null}
                    <TipButton tip="Fetch latest call result from Hunar" size="sm" variant="outline" onClick={() => refreshCall(call.id)}>
                      <RefreshCw className="size-3.5" /> Refresh
                    </TipButton>
                  </div>
                </div>
                {call.result && Object.keys(call.result).length > 0 ? (
                  <pre className="mt-3 overflow-auto rounded-lg border border-border bg-white p-3 font-mono text-xs text-slate-700">
                    {JSON.stringify(call.result, null, 2)}
                  </pre>
                ) : null}
              </div>
            );
          })}
          {!calls.length ? <p className="text-sm text-slate-500">No screening calls yet.</p> : null}
        </div>
      </Panel>
    </div>
  );
}
