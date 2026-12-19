import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { LayoutDashboard, Siren, Bot, Brain, BookOpen, FileText, Activity, BarChart3, Bell, Settings, Menu, PanelLeftClose, PanelLeftOpen, Search, Sparkles, LogOut } from "lucide-react";
import { useAuth } from "../AuthContext";
import { useToast } from "./Toast";

const NAV = [
  ["/dashboard", "Overview", LayoutDashboard], ["/incidents", "Incidents", Siren],
  ["/copilot", "AI Copilot", Bot, "Phase 2"], ["/memory", "Incident Memory", Brain, "Phase 2"],
  ["/runbooks", "Runbooks", BookOpen, "Phase 3"], ["/postmortems", "Post-Mortems", FileText, "Phase 3"],
  ["/health", "Service Health", Activity, "Phase 4"], ["/analytics", "Analytics", BarChart3, "Phase 4"],
  ["/notifications", "Notifications", Bell, "Phase 4"], ["/settings", "Settings", Settings, "Phase 4"],
];

export default function Layout() {
  const { user, org, logout } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");

  const search = (e) => { e.preventDefault(); nav(`/incidents?q=${encodeURIComponent(q.trim())}`); };
  const aside = (
    <aside className={`flex h-full flex-col border-r border-line bg-card ${collapsed ? "w-16" : "w-60"} transition-[width]`}>
      <div className="flex h-14 items-center gap-2 border-b border-line px-4">
        <Brain className="shrink-0 text-primary" size={22} />
        {!collapsed && <span className="font-semibold">IncidentMind <span className="text-accent">AI</span></span>}
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto p-2">
        {NAV.map(([to, label, Icon, phase]) =>
          phase ? (
            <div key={to} title={`Arrives in ${phase}`} className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-600">
              <Icon size={18} className="shrink-0" />
              {!collapsed && <><span className="flex-1">{label}</span><span className="rounded bg-white/5 px-1.5 text-[10px]">{phase}</span></>}
            </div>
          ) : (
            <NavLink key={to} to={to} onClick={() => setOpen(false)} title={label}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${isActive ? "bg-primary/15 text-white" : "text-slate-300 hover:bg-white/5"}`}>
              <Icon size={18} className="shrink-0" />{!collapsed && label}
            </NavLink>
          )
        )}
      </nav>
      <div className="border-t border-line p-2">
        {!collapsed && (
          <div className="mb-2 px-3 text-xs text-muted">
            <p className="truncate font-medium text-slate-200">{user.name}</p>
            <p className="truncate">{org?.name} · {user.role}</p>
          </div>
        )}
        <button onClick={() => { logout(); nav("/"); }} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-white/5" title="Log out">
          <LogOut size={18} className="shrink-0" />{!collapsed && "Log out"}
        </button>
      </div>
    </aside>
  );

  return (
    <div className="flex h-screen overflow-hidden">
      <div className="hidden lg:block">{aside}</div>
      {open && (
        <div className="fixed inset-0 z-40 flex lg:hidden"><div className="h-full">{aside}</div><div className="flex-1 bg-black/60" onClick={() => setOpen(false)} /></div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-3 border-b border-line px-4">
          <button className="hidden rounded p-1.5 hover:bg-white/10 lg:block" onClick={() => setCollapsed(!collapsed)} aria-label="Toggle sidebar">
            {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>
          <button className="rounded p-1.5 hover:bg-white/10 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={18} /></button>
          <form onSubmit={search} className="relative max-w-md flex-1">
            <Search size={16} className="absolute left-3 top-2.5 text-slate-500" />
            <input className="input pl-9" placeholder="Search incidents…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search incidents" />
          </form>
          <button className="btn-ghost ml-auto" onClick={() => toast.info("The AI assistant arrives in Phase 2.")}>
            <Sparkles size={16} className="text-primary" /><span className="hidden sm:inline">Ask AI</span>
          </button>
        </header>
        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <motion.div key={pathname} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
