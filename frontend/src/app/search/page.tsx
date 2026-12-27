"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, Mail, MessageSquare, PhoneCall } from "lucide-react";
import {
  api,
  type Agent,
  type Candidate,
  type Job,
  type OutreachCampaign,
  type ParsedJD,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { TipButton } from "@/components/tip-button";
import { Field, LivePill, PageHeader, Panel } from "@/components/page-shell";

type SearchResult = {
  parsed: ParsedJD;
  provider_used: string;
  fallback_reason?: string | null;
  people: Array<{ full_name: string; source: string; score: number; match_reasons?: string[] }>;
  saved: Candidate[];
};

export default function SearchPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [campaigns, setCampaigns] = useState<OutreachCampaign[]>([]);
  const [campaignDetail, setCampaignDetail] = useState<OutreachCampaign | null>(null);

  const [jobId, setJobId] = useState<number | "">("");
  const [provider, setProvider] = useState("auto");
  const [description, setDescription] = useState("");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [busy, setBusy] = useState(false);
  const [channels, setChannels] = useState({ voice: false, whatsapp: true, email: true });

  const loadBase = useCallback(async () => {
    const [j, a, camp] = await Promise.all([
      api.get<Job[]>("/api/jobs"),
      api.get<Agent[]>("/api/agents"),
      api.get<OutreachCampaign[]>("/api/outreach"),
    ]);
    setJobs(j);
    setAgents(a);
    setCampaigns(camp);
    return j;
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<Job[]>("/api/jobs"),
      api.get<Agent[]>("/api/agents"),
      api.get<OutreachCampaign[]>("/api/outreach"),
    ])
      .then(([j, a, camp]) => {
        if (!active) return;
        setJobs(j);
        setAgents(a);
        setCampaigns(camp);
        if (j[0]) {
          setJobId((current) => {
            if (current) return current;
            setDescription(j[0].description);
            return j[0].id;
          });
        }
      })
      .catch((e) => {
        if (active) toast.error(String((e as Error).message));
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!jobId) return;
    let active = true;
    api
      .get<Candidate[]>(`/api/candidates?job_id=${jobId}`)
      .then((rows) => {
        if (!active) return;
        setCandidates(rows);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [jobId]);

  const selectedHasDemoOrNoPhone = useMemo(
    () =>
      candidates
        .filter((c) => selected.includes(c.id))
        .some((c) => c.source === "demo" || !c.phone),
    [candidates, selected],
  );

  function handleJobChange(nextId: number) {
    setJobId(nextId);
    setSelected([]);
    setResult(null);
    setDescription(jobs.find((job) => job.id === nextId)?.description || "");
  }

  async function runSearch() {
    if (!jobId) return toast.error("Select a job");
    setBusy(true);
    try {
      const data = await api.post<SearchResult>("/api/search", {
        job_id: jobId,
        description,
        provider,
        limit: 20,
        save_to_job: true,
      });
      setResult(data);
      // Reload full candidate list for the job so manually added candidates aren't hidden
      const refreshed = await api.get<Candidate[]>(`/api/candidates?job_id=${jobId}`);
      setCandidates(refreshed);
      setSelected(data.saved.slice(0, 5).map((c) => c.id));
      toast.success(`Found ${data.people.length} via ${data.provider_used}`);
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function ensureOutreachAgent() {
    const existing = agents.find((a) => a.kind === "outreach");
    if (existing) return existing;
    const created = await api.post<Agent>("/api/agents", {
      kind: "outreach",
      language: "ENGLISH",
      voice_persona: "ROY",
    });
    setAgents((prev) => [created, ...prev]);
    return created;
  }

  async function launchOutreach() {
    if (!jobId || !selected.length) return toast.error("Select candidates");
    const channelList = Object.entries(channels)
      .filter(([, on]) => on)
      .map(([k]) => k);
    if (!channelList.length) return toast.error("Select at least one channel");
    setBusy(true);
    try {
      const agent = channels.voice ? await ensureOutreachAgent() : null;
      const res = await api.post<OutreachCampaign & { calls_placed: number; messages_sent: number; messages_simulated: number; failed_count: number }>(
        "/api/outreach/launch",
        {
          job_id: jobId,
          candidate_ids: selected,
          agent_id: agent?.id,
          channels: channelList,
        },
      );
      toast.success(
        `Campaign #${res.id}: ${res.messages_sent} sent, ${res.messages_simulated} simulated, ${res.calls_placed} calls`,
      );
      await loadBase();
      const detail = await api.get<OutreachCampaign>(`/api/outreach/${res.id}`);
      setCampaignDetail(detail);
    } catch (e) {
      toast.error(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }

  async function openCampaign(id: number) {
    try {
      setCampaignDetail(await api.get<OutreachCampaign>(`/api/outreach/${id}`));
    } catch (e) {
      toast.error(String((e as Error).message));
    }
  }

  function toggle(id: number) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function toggleAll() {
    if (selected.length === candidates.length) {
      setSelected([]);
    } else {
      setSelected(candidates.map((c) => c.id));
    }
  }

  const providerLive = result?.provider_used === "pdl" || result?.provider_used === "apollo";

  return (
    <div className="space-y-6">
      <PageHeader
        kicker="Module 02 · Explainable Search + Campaigns"
        title="People Search & Outreach"
        description="Match candidates with scored skill/city reasoning, launch multi-channel outreach, and inspect delivery logs."
        action={
          <LivePill live={providerLive} label={result ? `Last search: ${result.provider_used}` : "PDL/Apollo optional"} />
        }
      />

      <Panel title="Search from job description" description="Auto uses PDL → Apollo → built-in talent index with word-boundary scoring.">
        <div className="form-grid">
          <div className="form-grid-2">
            <Field label="Job">
              <select className="field-control" value={jobId} onChange={(e) => handleJobChange(Number(e.target.value))}>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title} · {j.location}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Provider">
              <select className="field-control" value={provider} onChange={(e) => setProvider(e.target.value)}>
                <option value="auto">Auto (PDL → Apollo → built-in)</option>
                <option value="pdl">People Data Labs</option>
                <option value="apollo">Apollo.io</option>
                <option value="demo">Built-in talent index</option>
              </select>
            </Field>
          </div>
          <Field label="Job description">
            <Textarea className="min-h-[110px]" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <div className="flex flex-wrap items-center gap-3">
            <TipButton tip="Search people and save matches to this job" disabled={busy} onClick={runSearch}>
              Search & save matches
            </TipButton>
            {result ? (
              <span className="text-sm text-slate-500">
                Provider: <Badge variant="outline">{result.provider_used}</Badge>
              </span>
            ) : null}
          </div>
          {result?.fallback_reason ? (
            <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <AlertTriangle className="size-3.5 shrink-0" />
              Fallback used: {result.fallback_reason}
            </div>
          ) : null}
        </div>
      </Panel>

      <Panel title={`Matched candidates (${candidates.length})`} description="Select recipients, choose channels, then launch campaign.">
        <div className="mb-4 flex flex-col gap-3 rounded-xl border border-border bg-slate-50 p-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap gap-4 text-sm text-slate-700">
            <label className="flex items-center gap-2 capitalize">
              <input
                type="checkbox"
                checked={channels.voice}
                onChange={(e) => setChannels((prev) => ({ ...prev, voice: e.target.checked }))}
              />
              <PhoneCall className="size-3.5 text-teal-700" /> Voice AI
            </label>
            <label className="flex items-center gap-2 capitalize">
              <input
                type="checkbox"
                checked={channels.whatsapp}
                onChange={(e) => setChannels((prev) => ({ ...prev, whatsapp: e.target.checked }))}
              />
              <MessageSquare className="size-3.5 text-emerald-700" /> WhatsApp
            </label>
            <label className="flex items-center gap-2 capitalize">
              <input
                type="checkbox"
                checked={channels.email}
                onChange={(e) => setChannels((prev) => ({ ...prev, email: e.target.checked }))}
              />
              <Mail className="size-3.5 text-sky-700" /> Email
            </label>
          </div>
          <TipButton
            tip="Start reachout for selected candidates"
            disabled={busy || !selected.length}
            onClick={launchOutreach}
          >
            Launch ({selected.length})
          </TipButton>
        </div>

        {channels.voice && selectedHasDemoOrNoPhone ? (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <AlertTriangle className="size-4 shrink-0" />
            Some selected candidates are demo profiles or lack phone numbers. Uncheck Voice AI to run simulated WhatsApp/Email safely.
          </div>
        ) : null}

        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-10">
                  <input
                    type="checkbox"
                    title="Select or clear all"
                    checked={candidates.length > 0 && selected.length === candidates.length}
                    onChange={toggleAll}
                  />
                </TableHead>
                <TableHead>Candidate</TableHead>
                <TableHead>Match reason</TableHead>
                <TableHead>Location</TableHead>
                <TableHead>Score</TableHead>
                <TableHead>Source</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {candidates.map((c) => (
                <TableRow key={c.id}>
                  <TableCell>
                    <input
                      type="checkbox"
                      title={`Select ${c.full_name}`}
                      checked={selected.includes(c.id)}
                      onChange={() => toggle(c.id)}
                    />
                  </TableCell>
                  <TableCell>
                    <div className="font-medium">{c.full_name}</div>
                    <div className="text-xs text-slate-500">{c.headline}</div>
                    <div className="text-[11px] text-slate-400">{c.phone || c.email}</div>
                  </TableCell>
                  <TableCell className="max-w-[260px]">
                    <div className="flex flex-wrap gap-1">
                      {(c.match_reasons || []).length ? (
                        (c.match_reasons || []).map((r) => (
                          <Badge key={r} variant="secondary" className="text-[10px]">
                            {r}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>{c.location}</TableCell>
                  <TableCell className="min-w-[110px]">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
                        <div className="h-full rounded-full bg-teal-600" style={{ width: `${Math.min(c.score, 100)}%` }} />
                      </div>
                      <span className="font-mono text-xs font-semibold text-teal-700">{c.score}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline">{c.source}</Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
        {!candidates.length ? <p className="mt-3 text-sm text-slate-500">Run a search to populate matches.</p> : null}
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2 lg:items-start">
        <Panel title={`Campaign history (${campaigns.length})`} description="Newest first. Click any campaign to inspect delivery logs.">
          <div className="space-y-2.5">
            {campaigns.map((camp) => (
              <button
                key={camp.id}
                type="button"
                onClick={() => openCampaign(camp.id)}
                className={`w-full rounded-xl border p-3.5 text-left transition ${
                  campaignDetail?.id === camp.id ? "border-teal-400 bg-teal-50/50" : "border-border bg-slate-50 hover:border-teal-300"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-slate-900">
                    #{camp.id} {camp.name}
                  </span>
                  <Badge variant={camp.status === "failed" ? "destructive" : "outline"}>{camp.status}</Badge>
                </div>
                <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600">
                  <span>Channels: {camp.channels.join(", ")}</span>
                  <span>· Sent: {camp.sent_count}</span>
                  <span>· Sim: {camp.simulated_count}</span>
                  <span>· Calls: {camp.call_count}</span>
                  {camp.failed_count > 0 ? <span className="text-rose-600">· Failed: {camp.failed_count}</span> : null}
                </div>
              </button>
            ))}
            {!campaigns.length ? <p className="text-sm text-slate-500">No outreach campaigns launched yet.</p> : null}
          </div>
        </Panel>

        <Panel
          title={campaignDetail ? `Campaign #${campaignDetail.id} delivery logs` : "Delivery logs"}
          description="Exact status and error details for every message and call."
        >
          {campaignDetail ? (
            <div className="max-h-96 space-y-2.5 overflow-auto pr-1">
              {(campaignDetail.messages || []).map((m) => (
                <div key={m.id} className="rounded-xl border border-border bg-slate-50 p-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {m.candidate_name || `Candidate #${m.candidate_id}`} · {m.channel}
                    </span>
                    <Badge variant={m.status === "failed" ? "destructive" : "outline"}>{m.status}</Badge>
                  </div>
                  <p className="mt-1.5 whitespace-pre-wrap text-slate-600">{m.body}</p>
                  {m.error_detail ? <p className="mt-1 font-mono text-[11px] text-rose-600">{m.error_detail}</p> : null}
                </div>
              ))}
              {(campaignDetail.calls || []).map((call) => (
                <div key={call.id} className="rounded-xl border border-teal-200 bg-teal-50/40 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">Voice · {call.callee_name}</span>
                    <Badge variant="outline">{call.status}</Badge>
                  </div>
                  {call.error_detail ? <p className="mt-1 text-rose-600">{call.error_detail}</p> : null}
                </div>
              ))}
              {!(campaignDetail.messages || []).length && !(campaignDetail.calls || []).length ? (
                <p className="text-sm text-slate-500">No messages or calls in this campaign.</p>
              ) : null}
            </div>
          ) : (
            <p className="text-sm text-slate-500">Select a campaign on the left to view logs.</p>
          )}
        </Panel>
      </div>
    </div>
  );
}
