import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, KanbanSquare, Plus, Table2, X } from "lucide-react";
import api, { errMsg } from "../api";
import { useAuth } from "../AuthContext";
import IncidentForm from "../components/IncidentForm";
import ResolveModal from "../components/ResolveModal";
import { useToast } from "../components/Toast";
import { EmptyState, ENVIRONMENTS, SEVERITIES, SeverityBadge, Skeleton, STATUSES, StatusBadge, timeAgo } from "../components/ui";

function Kanban({ items, onMove, canWrite }) {
  const [over, setOver] = useState(null);
  return (
    <div className="flex gap-3 overflow-x-auto pb-3">
      {STATUSES.map((s) => {
        const col = items.filter((i) => i.status === s);
        return (
          <div key={s} onDragOver={(e) => { e.preventDefault(); setOver(s); }} onDragLeave={() => setOver(null)}
            onDrop={(e) => { setOver(null); const id = e.dataTransfer.getData("id"); if (id) onMove(id, s); }}
            className={`w-64 shrink-0 rounded-xl border p-2 ${over === s ? "border-primary bg-primary/5" : "border-line bg-card/60"}`}>
            <div className="mb-2 flex items-center justify-between px-1 text-sm font-medium">{s}<span className="text-xs text-muted">{col.length}</span></div>
            <div className="space-y-2">
              {col.map((i) => (
                <Link key={i.id} to={`/incidents/${i.id}`} draggable={canWrite} onDragStart={(e) => e.dataTransfer.setData("id", i.id)}
                  className="block rounded-lg border border-line bg-navy p-3 text-sm hover:border-primary/60">
                  <div className="mb-1 flex items-center justify-between"><span className="text-xs text-muted">{i.incident_id}</span><SeverityBadge value={i.severity} /></div>
                  <p className="font-medium">{i.title}</p>
                  <p className="mt-1 text-xs text-muted">{i.service} · {i.assignee?.name || "Unassigned"}</p>
                </Link>
              ))}
              {!col.length && <p className="px-1 py-4 text-center text-xs text-slate-600">Nothing here</p>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function Incidents() {
  const { canWrite } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const [view, setView] = useState("table");
  const [data, setData] = useState(null);
  const [services, setServices] = useState([]);
  const [users, setUsers] = useState([]);
  const [creating, setCreating] = useState(false);
  const [resolving, setResolving] = useState(null);
  const [q, setQ] = useState(params.get("q") || "");

  const p = (k) => params.get(k) || "";
  const setParam = (k, v) => { const n = new URLSearchParams(params); v ? n.set(k, v) : n.delete(k); if (k !== "page") n.delete("page"); setParams(n, { replace: true }); };

  useEffect(() => { setQ(params.get("q") || ""); }, [params.get("q")]);
  useEffect(() => { const t = setTimeout(() => q !== p("q") && setParam("q", q), 300); return () => clearTimeout(t); }, [q]);
  useEffect(() => {
    api.get("/services").then((r) => setServices(r.data.items));
    api.get("/users").then((r) => setUsers(r.data.items));
  }, []);

  const load = useCallback(() => {
    const query = { q: p("q"), status: p("status"), severity: p("severity"), service: p("service"), environment: p("environment"), assigned_to: p("assigned_to"), page: p("page") || 1, per_page: view === "kanban" ? 100 : 10 };
    Object.keys(query).forEach((k) => !query[k] && delete query[k]);
    api.get("/incidents", { params: query }).then((r) => setData(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [params, view]);
  useEffect(() => { setData(null); load(); }, [load]);

  const move = async (id, status) => {
    const inc = data.items.find((i) => i.id === id);
    if (!inc || inc.status === status) return;
    if (status === "Resolved") return setResolving(inc);
    try { await api.put(`/incidents/${id}`, { status }); toast.success(`${inc.incident_id} moved to ${status}`); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const filtersOn = ["q", "status", "severity", "service", "environment", "assigned_to"].some(p);
  const sel = (k, label, opts) => (
    <select className="input w-auto" value={p(k)} onChange={(e) => setParam(k, e.target.value)} aria-label={label}>
      <option value="">{label}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">Incidents</h1>
        <div className="flex gap-2">
          <div className="flex rounded-lg border border-line p-0.5">
            {[["table", Table2, "Table view"], ["kanban", KanbanSquare, "Board view"]].map(([v, Icon, l]) => (
              <button key={v} aria-label={l} onClick={() => setView(v)} className={`rounded-md p-1.5 ${view === v ? "bg-primary text-white" : "text-slate-400"}`}><Icon size={16} /></button>
            ))}
          </div>
          {canWrite && <button className="btn-primary" onClick={() => setCreating(true)}><Plus size={16} />New incident</button>}
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <input className="input max-w-xs" placeholder="Search title, ID, errors…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search incidents" />
        {sel("status", "All statuses", STATUSES.map((s) => [s, s]))}
        {sel("severity", "All severities", SEVERITIES)}
        {sel("service", "All services", services.map((s) => [s.name, s.name]))}
        {sel("environment", "All environments", ENVIRONMENTS.map((e) => [e, e]))}
        {sel("assigned_to", "Any engineer", users.map((u) => [u.id, u.name]))}
        {filtersOn && <button className="btn-ghost" onClick={() => { setQ(""); setParams({}, { replace: true }); }}><X size={14} />Clear</button>}
      </div>

      {!data ? <div className="space-y-2">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
        : !data.items.length ? <div className="card"><EmptyState title={filtersOn ? "No incidents match these filters" : "No incidents yet"} hint={filtersOn ? "Try clearing a filter." : "Create the first incident to start building your history."} action={!filtersOn && canWrite && <button className="btn-primary mt-2" onClick={() => setCreating(true)}>New incident</button>} /></div>
        : view === "kanban" ? <Kanban items={data.items} onMove={move} canWrite={canWrite} />
        : (
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="text-left text-xs text-muted"><tr><th className="p-3">ID</th><th>Title</th><th>Service</th><th>Severity</th><th>Status</th><th>Assignee</th><th>Created</th></tr></thead>
              <tbody>{data.items.map((i) => (
                <tr key={i.id} onClick={() => nav(`/incidents/${i.id}`)} className="cursor-pointer border-t border-line hover:bg-white/5">
                  <td className="p-3 text-muted">{i.incident_id}</td><td className="max-w-xs truncate font-medium"><Link to={`/incidents/${i.id}`} onClick={(e) => e.stopPropagation()}>{i.title}</Link></td>
                  <td>{i.service}</td><td><SeverityBadge value={i.severity} /></td><td><StatusBadge value={i.status} /></td><td>{i.assignee?.name || <span className="text-muted">Unassigned</span>}</td><td className="text-muted">{timeAgo(i.created_at)}</td>
                </tr>))}</tbody>
            </table>
            <div className="flex items-center justify-between border-t border-line p-3 text-sm text-muted">
              <span>{data.total} incidents · page {data.page} of {data.pages}</span>
              <div className="flex gap-1">
                <button className="btn-ghost px-2 py-1" disabled={data.page <= 1} onClick={() => setParam("page", String(data.page - 1))} aria-label="Previous page"><ChevronLeft size={16} /></button>
                <button className="btn-ghost px-2 py-1" disabled={data.page >= data.pages} onClick={() => setParam("page", String(data.page + 1))} aria-label="Next page"><ChevronRight size={16} /></button>
              </div>
            </div>
          </div>
        )}
      {view === "kanban" && data && data.total > 100 && <p className="text-xs text-muted">Showing the 100 newest of {data.total}. Use filters to narrow the board.</p>}

      {creating && <IncidentForm onClose={() => setCreating(false)} onSaved={(inc) => { setCreating(false); nav(`/incidents/${inc.id}`); }} />}
      {resolving && <ResolveModal incident={resolving} onClose={() => setResolving(null)} onResolved={() => { setResolving(null); load(); }} />}
    </div>
  );
}
