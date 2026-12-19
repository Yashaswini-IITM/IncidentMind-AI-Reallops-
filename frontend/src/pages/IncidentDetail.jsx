import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Bot, CheckCircle2, Edit3, MessageSquarePlus, Trash2 } from "lucide-react";
import api, { errMsg } from "../api";
import { useAuth } from "../AuthContext";
import IncidentForm from "../components/IncidentForm";
import ResolveModal from "../components/ResolveModal";
import { useToast } from "../components/Toast";
import { Confirm, fmtDate, fmtDuration, SeverityBadge, Skeleton, STATUSES, StatusBadge } from "../components/ui";

const Block = ({ title, text, mono }) => text ? (
  <div><h3 className="mb-1 text-sm font-medium text-slate-300">{title}</h3><pre className={`whitespace-pre-wrap break-words rounded-lg bg-navy p-3 text-sm ${mono ? "font-mono text-xs" : "font-sans"}`}>{text}</pre></div>
) : null;

const dot = { detected: "bg-danger", acknowledged: "bg-warn", status_change: "bg-primary", assignment: "bg-accent", note: "bg-slate-400", root_cause: "bg-violet-400", resolved: "bg-success", update: "bg-slate-500", ai_recommendation: "bg-primary" };

export default function IncidentDetail() {
  const { id } = useParams();
  const { canWrite, isAdmin } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const [inc, setInc] = useState(null);
  const [events, setEvents] = useState([]);
  const [users, setUsers] = useState([]);
  const [modal, setModal] = useState(null);
  const [note, setNote] = useState("");

  const loadTimeline = () => api.get(`/incidents/${id}/timeline`).then((r) => setEvents(r.data.items));
  const load = useCallback(() => {
    api.get(`/incidents/${id}`).then((r) => setInc(r.data.incident)).catch((e) => { toast.error(errMsg(e)); nav("/incidents"); });
    loadTimeline();
  }, [id]);
  useEffect(() => { load(); api.get("/users").then((r) => setUsers(r.data.items)); }, [load]);

  const patch = async (body) => {
    try { const r = await api.put(`/incidents/${id}`, body); setInc(r.data.incident); loadTimeline(); toast.success("Incident updated"); } catch (e) { toast.error(errMsg(e)); }
  };
  const changeStatus = (s) => (s === "Resolved" ? setModal("resolve") : patch({ status: s }));
  const addNote = async (e) => {
    e.preventDefault();
    try { const r = await api.post(`/incidents/${id}/timeline`, { message: note }); setEvents(r.data.items); setNote(""); } catch (err) { toast.error(errMsg(err)); }
  };
  const remove = async () => {
    try { await api.delete(`/incidents/${id}`); toast.success("Incident deleted"); nav("/incidents"); } catch (e) { toast.error(errMsg(e)); }
  };

  if (!inc) return <div className="space-y-3"><Skeleton className="h-8 w-80" /><Skeleton className="h-40" /><Skeleton className="h-60" /></div>;
  const done = ["Resolved", "Closed"].includes(inc.status);
  const ttr = inc.resolved_at ? (new Date(inc.resolved_at) - new Date(inc.created_at)) / 60000 : null;
  const allowed = STATUSES.filter((s) => s !== "Closed" || inc.status === "Resolved" || inc.status === "Closed");

  return (
    <div className="space-y-4">
      <Link to="/incidents" className="inline-flex items-center gap-1 text-sm text-muted hover:text-white"><ArrowLeft size={14} />All incidents</Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm text-muted">{inc.incident_id} · {inc.service} · {inc.environment}</p>
          <h1 className="text-2xl font-semibold">{inc.title}</h1>
          <div className="mt-2 flex items-center gap-2"><SeverityBadge value={inc.severity} /><StatusBadge value={inc.status} /></div>
        </div>
        {canWrite && (
          <div className="flex flex-wrap gap-2">
            <Link to={`/copilot?incident=${inc.id}`} className="btn-ghost"><Bot size={16} />Ask Copilot</Link>
            {!done && <button className="btn-primary" onClick={() => setModal("resolve")}><CheckCircle2 size={16} />Resolve</button>}
            <button className="btn-ghost" onClick={() => setModal("edit")}><Edit3 size={16} />Edit</button>
            {isAdmin && <button className="btn-danger" onClick={() => setModal("delete")}><Trash2 size={16} />Delete</button>}
          </div>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card space-y-4 p-5 lg:col-span-2">
          <Block title="Description" text={inc.description} />
          <Block title="Error messages" text={inc.error_messages} mono />
          <Block title="Symptoms" text={inc.symptoms} />
          <Block title="Business impact" text={inc.business_impact} />
          <Block title="Logs" text={inc.logs} mono />
          <Block title="Root cause" text={inc.root_cause} />
          <Block title="Troubleshooting steps" text={inc.troubleshooting_steps} />
          <Block title="Failed resolution attempts" text={inc.failed_attempts} />
          <Block title="Successful resolution" text={inc.successful_resolution} />
          {!done && <p className="rounded-lg bg-white/5 p-3 text-sm text-muted">Root cause and resolution are recorded when you resolve the incident.</p>}
        </div>

        <div className="space-y-4">
          <div className="card space-y-3 p-5 text-sm">
            {canWrite && !["Closed"].includes(inc.status) && (
              <div><label className="label">Status</label><select className="input" value={inc.status} onChange={(e) => changeStatus(e.target.value)}>{allowed.map((s) => <option key={s}>{s}</option>)}</select></div>
            )}
            <div><label className="label">Assignee</label>
              {canWrite ? <select className="input" value={inc.assigned_to || ""} onChange={(e) => patch({ assigned_to: e.target.value || null })}><option value="">Unassigned</option>{users.filter((u) => u.role !== "viewer").map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select> : <p>{inc.assignee?.name || "Unassigned"}</p>}
            </div>
            <dl className="space-y-1 text-muted">
              <div className="flex justify-between"><dt>Created</dt><dd className="text-slate-200">{fmtDate(inc.created_at)}</dd></div>
              <div className="flex justify-between"><dt>Acknowledged</dt><dd className="text-slate-200">{fmtDate(inc.acknowledged_at)}</dd></div>
              <div className="flex justify-between"><dt>Resolved</dt><dd className="text-slate-200">{fmtDate(inc.resolved_at)}</dd></div>
              <div className="flex justify-between"><dt>Time to resolve</dt><dd className="text-slate-200">{fmtDuration(ttr)}</dd></div>
            </dl>
          </div>

          <div className="card p-5">
            <h2 className="mb-3 font-medium">Timeline</h2>
            {canWrite && (
              <form onSubmit={addNote} className="mb-4 flex gap-2">
                <input className="input" placeholder="Add a note or update…" value={note} onChange={(e) => setNote(e.target.value)} aria-label="New note" />
                <button className="btn-ghost px-3" disabled={!note.trim()} aria-label="Add note"><MessageSquarePlus size={16} /></button>
              </form>
            )}
            <ol className="relative space-y-4 border-l border-line pl-4">
              {events.map((e) => (
                <li key={e.id} className="relative text-sm">
                  <span className={`absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full ${dot[e.type] || "bg-slate-500"}`} />
                  <p>{e.message}</p><p className="text-xs text-muted">{e.actor_name} · {fmtDate(e.created_at)}</p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>

      {modal === "edit" && <IncidentForm incident={inc} onClose={() => setModal(null)} onSaved={(i) => { setInc(i); setModal(null); loadTimeline(); }} />}
      {modal === "resolve" && <ResolveModal incident={inc} onClose={() => setModal(null)} onResolved={(i) => { setInc(i); setModal(null); loadTimeline(); }} />}
      {modal === "delete" && <Confirm danger title="Delete incident?" message={`${inc.incident_id} and its timeline will be permanently deleted.`} confirmLabel="Delete" onClose={() => setModal(null)} onConfirm={remove} />}
    </div>
  );
}
