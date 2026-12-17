import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, BookOpen, Brain, CheckCircle2, Clock, Lightbulb, Repeat, Siren, Sparkles, Timer } from "lucide-react";
import api, { errMsg } from "../api";
import { useToast } from "../components/Toast";
import { EmptyState, SeverityBadge, Skeleton, StatusBadge, fmtDuration, timeAgo } from "../components/ui";

const SEV_COLORS = { P1: "#EF4444", P2: "#F59E0B", P3: "#22D3EE", P4: "#64748B" };
const tip = { contentStyle: { background: "#0B1120", border: "1px solid #1F2937", borderRadius: 8, fontSize: 12 } };
const tick = { fill: "#94A3B8", fontSize: 11 };

function Kpi({ icon: Icon, label, value, hint, color = "text-primary" }) {
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between text-sm text-muted">{label}<Icon size={16} className={color} /></div>
      <p className="mt-2 text-2xl font-semibold">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}
const Chart = ({ title, children, empty }) => (
  <div className="card p-4"><h3 className="mb-3 text-sm font-medium">{title}</h3>{empty ? <p className="py-10 text-center text-sm text-muted">No data yet</p> : <div className="h-60">{children}</div>}</div>
);

export default function Dashboard() {
  const toast = useToast();
  const [days, setDays] = useState(30);
  const [d, setD] = useState(null);

  useEffect(() => {
    setD(null);
    api.get("/analytics/dashboard", { params: { days } }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [days]);

  if (!d) return <div className="space-y-4"><Skeleton className="h-8 w-48" /><div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">{Array.from({ length: 10 }).map((_, i) => <Skeleton key={i} className="h-24" />)}</div><Skeleton className="h-64" /></div>;
  const k = d.kpis;
  const pct = (v) => (v == null ? "—" : `${v}%`);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">Overview</h1>
        <select className="input w-auto" value={days} onChange={(e) => setDays(+e.target.value)} aria-label="Date range">
          {[7, 30, 90, 365].map((n) => <option key={n} value={n}>Last {n} days</option>)}
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Kpi icon={Siren} label="Total incidents" value={k.total} />
        <Kpi icon={Activity} label="Active incidents" value={k.active} color="text-warn" />
        <Kpi icon={AlertTriangle} label="Critical (P1)" value={k.critical} hint={`${k.critical_active} active`} color="text-danger" />
        <Kpi icon={CheckCircle2} label="Resolved" value={k.resolved} color="text-success" />
        <Kpi icon={Repeat} label="Recurrence rate" value={pct(k.recurrence_rate)} hint="Repeat service + root cause" color="text-accent" />
        <Kpi icon={Timer} label="MTTR" value={fmtDuration(k.mttr_minutes)} hint="Mean time to resolve" color="text-accent" />
        <Kpi icon={Clock} label="MTTA" value={fmtDuration(k.mtta_minutes)} hint="Mean time to acknowledge" color="text-accent" />
        <Kpi icon={Brain} label="Historical incidents retrieved" value={k.historical_retrieved} hint="Across Copilot analyses" />
        <Kpi icon={Sparkles} label="Successful AI recommendations" value={k.successful_ai_recommendations} hint="Needs feedback (Phase 3)" />
        <Kpi icon={BookOpen} label="Available runbooks" value={k.available_runbooks} hint="Starts in Phase 3" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2"><Chart title="Incident trend" empty={!d.trend.some((t) => t.created || t.resolved)}>
          <ResponsiveContainer><AreaChart data={d.trend}><CartesianGrid stroke="#1F2937" vertical={false} /><XAxis dataKey="date" tick={tick} tickFormatter={(v) => v.slice(5)} minTickGap={24} /><YAxis tick={tick} allowDecimals={false} /><Tooltip {...tip} /><Legend />
            <Area dataKey="created" stroke="#8B5CF6" fill="#8B5CF6" fillOpacity={0.25} name="Created" /><Area dataKey="resolved" stroke="#10B981" fill="#10B981" fillOpacity={0.2} name="Resolved" /></AreaChart></ResponsiveContainer></Chart></div>
        <div className="card flex flex-col p-4">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-medium"><Lightbulb size={16} className="text-warn" />Data insights</h3>
          {d.insights.length ? <ul className="space-y-2 text-sm text-slate-300">{d.insights.map((t) => <li key={t} className="rounded-lg bg-white/5 p-2">{t}</li>)}</ul> : <p className="text-sm text-muted">Insights appear once incidents exist.</p>}
          <p className="mt-auto pt-3 text-xs text-muted">Rule-based from your stored incidents. LLM-written insights are not part of this build.</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Chart title="Incidents by severity" empty={!d.by_severity.length}>
          <ResponsiveContainer><PieChart><Pie data={d.by_severity} dataKey="count" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={2}>{d.by_severity.map((s) => <Cell key={s.name} fill={SEV_COLORS[s.name]} />)}</Pie><Tooltip {...tip} /><Legend /></PieChart></ResponsiveContainer></Chart>
        <Chart title="Incidents by service" empty={!d.by_service.length}>
          <ResponsiveContainer><BarChart data={d.by_service} layout="vertical" margin={{ left: 40 }}><CartesianGrid stroke="#1F2937" horizontal={false} /><XAxis type="number" tick={tick} allowDecimals={false} /><YAxis type="category" dataKey="name" tick={tick} width={120} /><Tooltip {...tip} /><Bar dataKey="count" fill="#22D3EE" radius={3} /></BarChart></ResponsiveContainer></Chart>
        <Chart title="Root cause distribution" empty={!d.root_causes.length}>
          <ResponsiveContainer><BarChart data={d.root_causes} layout="vertical" margin={{ left: 40 }}><CartesianGrid stroke="#1F2937" horizontal={false} /><XAxis type="number" tick={tick} allowDecimals={false} /><YAxis type="category" dataKey="name" tick={tick} width={120} tickFormatter={(v) => (v.length > 18 ? v.slice(0, 17) + "…" : v)} /><Tooltip {...tip} /><Bar dataKey="count" fill="#8B5CF6" radius={3} /></BarChart></ResponsiveContainer></Chart>
        <Chart title="Resolution time (avg hours, by day resolved)" empty={!d.resolution_trend.length}>
          <ResponsiveContainer><LineChart data={d.resolution_trend}><CartesianGrid stroke="#1F2937" vertical={false} /><XAxis dataKey="date" tick={tick} tickFormatter={(v) => v.slice(5)} minTickGap={24} /><YAxis tick={tick} /><Tooltip {...tip} /><Line dataKey="hours" stroke="#F59E0B" dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer></Chart>
        <div className="card p-4"><h3 className="mb-3 text-sm font-medium">Recurring incident patterns</h3>
          {d.recurring.length ? <ul className="space-y-2 text-sm">{d.recurring.map((r) => <li key={r.service + r.root_cause} className="rounded-lg bg-white/5 p-2"><span className="font-medium">{r.service}</span> <span className="text-muted">× {r.count}</span><p className="text-slate-300 first-letter:uppercase">{r.root_cause}</p></li>)}</ul> : <p className="py-10 text-center text-sm text-muted">No repeated root causes yet</p>}</div>
        <div className="card p-4"><h3 className="mb-3 text-sm font-medium">AI recommendation acceptance rate</h3><p className="py-10 text-center text-sm text-muted">Acceptance is measured from engineer feedback, which arrives in Phase 3.</p></div>
      </div>

      <div className="card overflow-x-auto p-4">
        <div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-medium">Recent incidents</h3><Link to="/incidents" className="text-sm text-accent">View all</Link></div>
        {d.recent.length ? (
          <table className="w-full min-w-[640px] text-sm"><thead className="text-left text-xs text-muted"><tr><th className="pb-2">ID</th><th>Title</th><th>Service</th><th>Severity</th><th>Status</th><th>Created</th></tr></thead>
            <tbody>{d.recent.map((i) => (
              <tr key={i.id} className="border-t border-line hover:bg-white/5"><td className="py-2 text-muted">{i.incident_id}</td><td><Link className="hover:text-accent" to={`/incidents/${i.id}`}>{i.title}</Link></td><td>{i.service}</td><td><SeverityBadge value={i.severity} /></td><td><StatusBadge value={i.status} /></td><td className="text-muted">{timeAgo(i.created_at)}</td></tr>))}</tbody></table>
        ) : <EmptyState title="No incidents yet" hint="Create your first incident, or run the seed script for demo data." />}
      </div>
    </div>
  );
}
