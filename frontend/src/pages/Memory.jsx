import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Archive, ArchiveRestore, Brain, ChevronLeft, ChevronRight, Edit3, RefreshCw, Search, Trash2 } from "lucide-react";
import api, { errMsg, fieldErrors } from "../api";
import { useAuth } from "../AuthContext";
import { useToast } from "../components/Toast";
import { Confirm, EmptyState, Field, fmtDate, Modal, Skeleton } from "../components/ui";

const TYPES = [["", "All"], ["episodic", "Episodic"], ["semantic", "Semantic"], ["procedural", "Procedural"]];
const typeStyle = { episodic: "bg-cyan-500/10 text-cyan-300", semantic: "bg-violet-500/15 text-violet-300", procedural: "bg-emerald-500/10 text-emerald-300" };
const verLabel = { resolved: "Engineer-confirmed", corrected: "Corrected by team", verified: "Verified" };

function EditModal({ m, onClose, onSaved }) {
  const toast = useToast();
  const [f, setF] = useState({ title: m.title, root_cause: m.root_cause, resolution: m.resolution || "", failed_attempts: m.failed_attempts || "" });
  const [errors, setErrors] = useState({});
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const save = async (e) => {
    e.preventDefault();
    try { const r = await api.put(`/memory/${m.id}`, f); toast.success("Memory corrected"); onSaved(r.data.memory); } catch (err) { setErrors(fieldErrors(err)); toast.error(errMsg(err)); }
  };
  return (
    <Modal title="Review and correct memory" onClose={onClose}>
      <form onSubmit={save} className="space-y-3" noValidate>
        <p className="text-xs text-muted">Corrections change this memory only (the source incident is untouched) and mark it "Corrected by team". It will be re-embedded.</p>
        <Field label="Title"><input className="input" value={f.title} onChange={set("title")} /></Field>
        <Field label="Root cause" error={errors.root_cause}><textarea className="input" rows={2} value={f.root_cause} onChange={set("root_cause")} /></Field>
        <Field label="Resolution"><textarea className="input" rows={2} value={f.resolution} onChange={set("resolution")} /></Field>
        <Field label="What did not work"><textarea className="input" rows={2} value={f.failed_attempts} onChange={set("failed_attempts")} /></Field>
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary">Save</button></div>
      </form>
    </Modal>
  );
}

export default function Memory() {
  const { canWrite, isAdmin } = useAuth();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get("q") || "");
  const [semantic, setSemantic] = useState(false);
  const [filters, setFilters] = useState({ type: "", service: "", verification: "", status: "active" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [services, setServices] = useState([]);
  const [edit, setEdit] = useState(null);
  const [del, setDel] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.get("/services").then((r) => setServices(r.data.items)); }, []);
  const load = useCallback(async () => {
    setData(null);
    try {
      if (semantic && q.trim().length >= 3) {
        const r = await api.post("/memory/search", { query: q, type: filters.type, service: filters.service, status: filters.status });
        setData({ items: r.data.items, total: r.data.items.length, page: 1, pages: 1, mode: r.data.mode, ranked: true });
      } else {
        const r = await api.get("/memory", { params: { ...filters, q: semantic ? "" : q, page } });
        setData(r.data);
      }
    } catch (e) { toast.error(errMsg(e)); setData({ items: [], total: 0, page: 1, pages: 1 }); }
  }, [filters, page, semantic, q]);
  useEffect(() => { const t = setTimeout(load, 300); return () => clearTimeout(t); }, [load]);

  const setF = (k) => (e) => { setPage(1); setFilters({ ...filters, [k]: e.target.value }); };
  const setStatus = async (m, status) => { try { await api.put(`/memory/${m.id}`, { status }); toast.success(status === "archived" ? "Memory archived" : "Memory restored"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const remove = async () => { try { await api.delete(`/memory/${del.id}`); toast.success("Memory deleted"); setDel(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  const rebuild = async () => { setBusy(true); try { const r = await api.post("/memory/reindex"); toast.success(`Rebuilt memory: ${r.data.total} records (${r.data.mode} mode)`); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const sel = (k, label, opts) => <select className="input w-auto" value={filters[k]} onChange={setF(k)} aria-label={label}><option value="">{label}</option>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="flex items-center gap-2 text-2xl font-semibold"><Brain className="text-primary" />Incident Memory</h1>
        {isAdmin && <button className="btn-ghost" onClick={rebuild} disabled={busy}><RefreshCw size={16} className={busy ? "animate-spin" : ""} />Rebuild memory</button>}
      </div>
      <p className="text-sm text-muted">Memory is built from resolved incidents. Episodic = one incident, Semantic = recurring pattern, Procedural = fix that worked.</p>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[240px] flex-1"><Search size={16} className="absolute left-3 top-2.5 text-slate-500" /><input className="input pl-9" placeholder={semantic ? "Describe a problem to find similar memories…" : "Filter by keyword…"} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search memory" /></div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={semantic} onChange={(e) => setSemantic(e.target.checked)} />Semantic search</label>
        {sel("type", "All types", TYPES.slice(1))}
        {sel("service", "All services", services.map((s) => [s.name, s.name]))}
        {sel("verification", "Any verification", Object.entries(verLabel))}
        <select className="input w-auto" value={filters.status} onChange={setF("status")} aria-label="Status"><option value="active">Active</option><option value="archived">Archived</option></select>
      </div>
      {data?.mode === "demo" && semantic && <p className="rounded-lg border border-warn/40 bg-warn/10 p-2 text-sm text-amber-200">Demo mode: semantic search uses keyword overlap. Set OPENAI_API_KEY for true semantic matching.</p>}

      {!data ? <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-44" />)}</div>
        : !data.items.length ? <div className="card"><EmptyState title="No memories found" hint="Resolve incidents with a root cause and fix to build memory, or adjust the filters." /></div>
        : <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{data.items.map((m) => (
          <div key={m.id} className="card flex flex-col gap-2 p-4 text-sm">
            <div className="flex items-center gap-2"><span className={`rounded px-1.5 py-0.5 text-xs ${typeStyle[m.type]}`}>{m.type}</span>{m.similarity != null && <span className="text-xs text-muted">match {Math.round(m.similarity * 100)}%</span>}<span className="ml-auto text-xs text-muted">{verLabel[m.verification]}</span></div>
            <h3 className="font-medium">{m.title}</h3>
            <p className="text-xs text-muted">{m.service}{m.error_signature && ` · ${m.error_signature.slice(0, 60)}`}</p>
            <p><span className="text-muted">Root cause: </span>{m.root_cause}</p>
            {m.resolution && <p><span className="text-muted">Fix: </span>{m.resolution}</p>}
            <p className="text-xs text-muted">Sources: {m.source_incidents?.map((id, i) => <span key={id}>{i > 0 && ", "}<Link className="text-accent" to={`/incidents?q=${id}`}>{id}</Link></span>)}</p>
            <p className="mt-auto text-xs text-muted">Used {m.usage_count || 0}× · created {fmtDate(m.created_at)} · updated {fmtDate(m.updated_at)}</p>
            {canWrite && <div className="flex gap-1 border-t border-line pt-2">
              <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setEdit(m)}><Edit3 size={13} />Correct</button>
              {m.status === "archived" ? <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setStatus(m, "active")}><ArchiveRestore size={13} />Restore</button> : <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setStatus(m, "archived")}><Archive size={13} />Archive</button>}
              {isAdmin && <button className="btn-danger ml-auto px-2 py-1 text-xs" onClick={() => setDel(m)}><Trash2 size={13} />Delete</button>}
            </div>}
          </div>))}</div>}

      {data && !data.ranked && data.pages > 1 && (
        <div className="flex items-center justify-center gap-3 text-sm text-muted">
          <button className="btn-ghost px-2 py-1" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page"><ChevronLeft size={16} /></button>Page {data.page} of {data.pages}
          <button className="btn-ghost px-2 py-1" disabled={page >= data.pages} onClick={() => setPage(page + 1)} aria-label="Next page"><ChevronRight size={16} /></button>
        </div>)}
      {edit && <EditModal m={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }} />}
      {del && <Confirm danger title="Delete this memory?" message="It will no longer be used for recommendations. Source incidents are not affected." confirmLabel="Delete" onClose={() => setDel(null)} onConfirm={remove} />}
    </div>
  );
}
