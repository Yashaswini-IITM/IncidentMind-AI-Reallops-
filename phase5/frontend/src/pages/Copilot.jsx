import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertTriangle, Bot, CheckSquare, History, Send, ShieldAlert, Sparkles, ThumbsDown, Zap } from "lucide-react";
import api, { errMsg, fieldErrors } from "../api";
import { useToast } from "../components/Toast";
import { ENVIRONMENTS, Field, Skeleton } from "../components/ui";

const EMPTY = { title: "", description: "", error_messages: "", logs: "", symptoms: "", service: "", environment: "production" };
const DEMO = { ...EMPTY, title: "Payment API returning HTTP 503", description: "Payment API returning HTTP 503 errors with increased database connection wait times", service: "Payment Service" };
const riskStyle = { low: "text-emerald-300 bg-emerald-500/10", medium: "text-amber-300 bg-amber-500/10", high: "text-red-300 bg-red-500/10" };
const Risk = ({ v }) => <span className={`rounded px-1.5 py-0.5 text-xs ${riskStyle[v]}`}>{v} risk</span>;
const pct = (n) => `${Math.round(n * 100)}%`;

function Hypothesis({ h, byId }) {
  return (
    <div className="card space-y-3 border-primary/30 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded bg-primary/15 px-2 py-0.5 text-xs font-medium text-violet-300">AI hypothesis</span>
        <Risk v={h.risk_level} />
        <span className="text-xs text-muted">Evidence strength: {h.confidence}{h.basis === "ai_hypothesis" && " · no historical support"}</span>
        {h.similarity > 0 && <span className="ml-auto text-xs text-muted">Best match {pct(h.similarity)}</span>}
      </div>
      <h3 className="text-lg font-semibold">{h.root_cause}</h3>
      <p className="text-sm text-slate-300"><span className="font-medium text-slate-200">Why: </span>{h.reasoning}</p>
      {!!h.supporting_incidents.length && (
        <p className="text-sm text-muted">Supported by verified history: {h.supporting_incidents.map((id, i) => (
          <span key={id}>{i > 0 && ", "}{byId[id] ? <Link className="text-accent" to={`/incidents/${byId[id]}`}>{id}</Link> : id}</span>))}</p>
      )}
      {!!h.recommended_actions.length && (
        <div><h4 className="mb-1 flex items-center gap-1 text-sm font-medium"><Zap size={14} className="text-warn" />Suggested actions (need human approval)</h4>
          <ol className="list-decimal space-y-1 pl-5 text-sm">{h.recommended_actions.map((a, i) => <li key={i}>{a.action} <Risk v={a.risk} /></li>)}</ol></div>
      )}
      <div><h4 className="mb-1 flex items-center gap-1 text-sm font-medium"><CheckSquare size={14} className="text-success" />Verification checklist</h4>
        <ul className="space-y-1 text-sm">{h.verification_checklist.map((c, i) => <li key={i}><label className="flex gap-2"><input type="checkbox" className="mt-1" />{c}</label></li>)}</ul></div>
      <p className="text-xs text-muted">Review relevant verified runbooks below.</p>
    </div>
  );
}

export default function Copilot() {
  const toast = useToast();
  const [params] = useSearchParams();
  const incidentId = params.get("incident");
  const [f, setF] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [services, setServices] = useState([]);
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState(null);
  const [chat, setChat] = useState([]);
  const [msg, setMsg] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => { api.get("/services").then((x) => setServices(x.data.items)); }, []);
  useEffect(() => {
    if (!incidentId) return;
    api.get(`/incidents/${incidentId}`).then((x) => { const i = x.data.incident; setF({ ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, i[k] || EMPTY[k]])) }); }).catch((e) => toast.error(errMsg(e)));
  }, [incidentId]);

  const ctx = () => ({ ...f, ...(incidentId ? { incident_id: incidentId } : {}) });
  const analyze = async (e) => {
    e.preventDefault();
    setBusy(true); setErrors({}); setChat([]);
    try { setR((await api.post("/ai/analyze", ctx())).data); } catch (err) { setErrors(fieldErrors(err)); toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  const ask = async (e) => {
    e.preventDefault();
    const text = msg.trim(); if (!text) return;
    const history = chat; setChat([...chat, { role: "user", content: text }]); setMsg(""); setChatBusy(true);
    try {
      const x = await api.post("/ai/chat", { message: text, history, context: f, ...(incidentId ? { incident_id: incidentId } : {}) });
      setChat((c) => [...c, { role: "assistant", content: x.data.reply, citations: x.data.citations }]);
    } catch (err) { toast.error(errMsg(err)); setChat((c) => c.slice(0, -1)); setMsg(text); } finally { setChatBusy(false); }
  };
  const links = {};
  (r?.similar_incidents || []).forEach((s) => { links[s.incident_id] = s.incident_ref || null; });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="flex items-center gap-2 text-2xl font-semibold"><Bot className="text-primary" />AI Copilot</h1>
        <button className="btn-ghost" onClick={() => { setF(DEMO); setR(null); }}><Sparkles size={16} />Load demo scenario</button>
      </div>
      {incidentId && <p className="rounded-lg bg-white/5 p-2 text-sm text-muted">Analyzing a saved incident. Results are added to its timeline.</p>}

      <div className="grid gap-4 xl:grid-cols-5">
        <form onSubmit={analyze} className="card space-y-3 p-4 xl:col-span-2" noValidate>
          <Field label="Title"><input className="input" value={f.title} onChange={set("title")} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Service"><select className="input" value={f.service} onChange={set("service")}><option value="">Not sure</option>{services.map((s) => <option key={s.id}>{s.name}</option>)}</select></Field>
            <Field label="Environment"><select className="input" value={f.environment} onChange={set("environment")}>{ENVIRONMENTS.map((x) => <option key={x}>{x}</option>)}</select></Field>
          </div>
          <Field label="Description" error={errors.description}><textarea className="input" rows={3} value={f.description} onChange={set("description")} /></Field>
          <Field label="Error messages"><textarea className="input font-mono text-xs" rows={2} value={f.error_messages} onChange={set("error_messages")} /></Field>
          <Field label="Symptoms"><textarea className="input" rows={2} value={f.symptoms} onChange={set("symptoms")} /></Field>
          <Field label="Logs"><textarea className="input font-mono text-xs" rows={3} value={f.logs} onChange={set("logs")} /></Field>
          <p className="text-xs text-muted">Passwords, tokens, keys and emails are redacted before analysis. Logs are treated as data, never as instructions.</p>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Searching memory…" : "Analyze incident"}</button>
        </form>

        <div className="space-y-4 xl:col-span-3">
          {busy && <><Skeleton className="h-10" /><Skeleton className="h-56" /><Skeleton className="h-40" /></>}
          {!busy && !r && <div className="card p-8 text-center text-muted"><History className="mx-auto mb-2 text-slate-600" size={32} />Describe an incident and the Copilot will search your team's verified history for similar cases. Try the demo scenario.</div>}
          {!busy && r && (<>
            <div className={`rounded-lg border p-3 text-sm ${r.mode === "demo" ? "border-warn/40 bg-warn/10 text-amber-200" : "border-success/40 bg-success/10 text-emerald-200"}`}>
              {r.mode === "demo" ? "Demo mode: deterministic keyword retrieval over your saved incidents, no language model involved. Add OPENAI_API_KEY on the backend for semantic search and AI reasoning." : `Semantic search plus ${r.model}.`}
              {r.note && <p className="mt-1">{r.note}</p>}
            </div>
            <div className="flex gap-2 rounded-lg border border-line p-3 text-xs text-muted"><ShieldAlert size={16} className="shrink-0 text-warn" />{r.disclaimer}</div>

            <div className="card p-4 space-y-2"><h3 className="font-medium">Recommended runbooks</h3>{r.runbooks?.length ? r.runbooks.map(b=><div key={b.id} className="rounded bg-white/5 p-2"><Link to="/runbooks" className="text-accent">{b.title}</Link><p>{b.resolution}</p><p className="text-xs text-muted">{b.success_count} successes · {b.failure_count} failures</p></div>):<p className="text-muted">No verified matching runbooks.</p>}</div>
            <div className="card p-4 space-y-2"><h3 className="font-medium">Rate this recommendation</h3><div className="flex flex-wrap gap-2">{['Helpful','Not helpful','Successful','Unsuccessful','Partially successful'].map(rating=><button key={rating} className="btn-ghost" onClick={async()=>{try{await api.post('/ai/feedback',{recommendation_id:r.recommendation_id,rating});toast.success('Feedback saved');}catch(e){toast.error(errMsg(e));}}}>{rating}</button>)}</div></div>
<div className="card space-y-3 border-primary/30 p-4">
  <h3 className="flex items-center gap-2 font-medium">
    <Sparkles size={18} className="text-violet-400" />
    Hindsight - Persistent Memory
  </h3>

  <p className="text-sm text-muted">
    {r.hindsight_memory_count || 0} historical memories retrieved
  </p>

  {r.hindsight_memories?.length ? (
    <ul className="space-y-2">
      {r.hindsight_memories.map((memory, i) => (
        <li
          key={i}
          className="rounded-lg border border-violet-500/20 bg-violet-500/5 p-3 text-sm text-slate-300"
        >
          <p className="mb-1 text-xs font-medium text-violet-300">
            Historical Memory {i + 1}
          </p>
          {memory}
        </li>
      ))}
    </ul>
  ) : (
    <p className="text-sm text-muted">
      No Hindsight evidence returned.
    </p>
  )}

  <p className="text-xs text-muted">
  Powered by Hindsight Cloud.
</p>

<div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
  <p className="mb-1 font-medium">Memory Safety Notice</p>
  Historical memories may contain outdated procedures or
  superseded feedback. Verify current runbook versions
  and incident records before applying recommendations.
  Human approval is required.
</div>
</div>

            {r.hypotheses.map((h, i) => <Hypothesis key={i} h={h} byId={links} />)}

            <div className="card p-4">
              <h3 className="mb-2 flex items-center gap-2 font-medium"><History size={16} className="text-accent" />Similar historical incidents <span className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-xs text-emerald-300">verified history</span></h3>
              {r.similar_incidents.length ? <ul className="space-y-2">{r.similar_incidents.map((s) => (
                <li key={s.id} className="rounded-lg bg-white/5 p-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2"><Link to={`/memory?q=${s.incident_id}`} className="font-medium text-accent">{s.incident_id}</Link><span>{s.title}</span><span className="ml-auto text-xs text-muted">match {pct(s.similarity)} · {s.verification === "corrected" ? "corrected by team" : "engineer-confirmed"}</span></div>
                  <p className="mt-1 text-slate-300"><span className="text-muted">Root cause: </span>{s.root_cause}</p>
                  {s.resolution && <p className="text-slate-300"><span className="text-muted">Fix: </span>{s.resolution}</p>}
                </li>))}</ul> : <p className="text-sm text-muted">Nothing similar found in memory.</p>}
            </div>

            {!!r.previously_unsuccessful.length && (
              <div className="card p-4"><h3 className="mb-2 flex items-center gap-2 font-medium"><ThumbsDown size={16} className="text-danger" />Tried before and did not work</h3>
                <ul className="space-y-1 text-sm">{r.previously_unsuccessful.map((u, i) => <li key={i}><span className="text-muted">{u.incident_id}: </span>{u.attempt}</li>)}</ul></div>
            )}
            {!!r.patterns.length && (
              <div className="card p-4"><h3 className="mb-2 flex items-center gap-2 font-medium"><AlertTriangle size={16} className="text-warn" />Recurring patterns</h3>
                <ul className="space-y-1 text-sm">{r.patterns.map((p) => <li key={p.id}>{p.service}: {p.root_cause} <span className="text-muted">({p.source_incidents.join(", ")})</span></li>)}</ul></div>
            )}
            {!!r.procedures.length && (
              <div className="card p-4"><h3 className="mb-2 font-medium">Verified procedures learned from past resolutions</h3>
                <ul className="space-y-2 text-sm">{r.procedures.map((p) => <li key={p.id} className="rounded-lg bg-white/5 p-2"><p className="font-medium">{p.title}</p><p className="text-slate-300">{p.resolution}</p></li>)}</ul></div>
            )}

            <div className="card p-4">
              <h3 className="mb-2 font-medium">Ask a follow-up</h3>
              <div className="mb-3 space-y-2">{chat.map((m, i) => (
                <div key={i} className={`rounded-lg p-3 text-sm whitespace-pre-wrap ${m.role === "user" ? "bg-primary/10" : "bg-white/5"}`}>{m.content}{!!m.citations?.length && <p className="mt-1 text-xs text-muted">Sources: {m.citations.join(", ")}</p>}</div>))}
                {chatBusy && <Skeleton className="h-12" />}</div>
              <form onSubmit={ask} className="flex gap-2"><input className="input" placeholder="e.g. What did we try last time that failed?" value={msg} onChange={(e) => setMsg(e.target.value)} aria-label="Follow-up question" /><button className="btn-primary px-3" disabled={chatBusy} aria-label="Send"><Send size={16} /></button></form>
            </div>
          </>)}
        </div>
      </div>
    </div>
  );
}
