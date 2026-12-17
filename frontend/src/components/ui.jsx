import { useEffect } from "react";
import { X, Inbox } from "lucide-react";

export const SEVERITIES = [["P1", "P1 – Critical"], ["P2", "P2 – High"], ["P3", "P3 – Medium"], ["P4", "P4 – Low"]];
export const STATUSES = ["Open", "Investigating", "Identified", "Monitoring", "Resolved", "Closed"];
export const ENVIRONMENTS = ["production", "staging", "development"];

const sevStyle = {
  P1: "bg-red-500/15 text-red-300 border-red-500/40", P2: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  P3: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40", P4: "bg-slate-500/15 text-slate-300 border-slate-500/40",
};
const statusStyle = {
  Open: "bg-red-500/10 text-red-300", Investigating: "bg-amber-500/10 text-amber-300", Identified: "bg-violet-500/15 text-violet-300",
  Monitoring: "bg-cyan-500/10 text-cyan-300", Resolved: "bg-emerald-500/10 text-emerald-300", Closed: "bg-slate-500/15 text-slate-300",
};
export const SeverityBadge = ({ value }) => <span className={`rounded border px-1.5 py-0.5 text-xs font-semibold ${sevStyle[value]}`}>{value}</span>;
export const StatusBadge = ({ value }) => <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${statusStyle[value]}`}>{value}</span>;

export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "—");
export const fmtDuration = (min) => {
  if (min == null) return "—";
  if (min < 60) return `${Math.round(min)}m`;
  if (min < 1440) return `${Math.floor(min / 60)}h ${Math.round(min % 60)}m`;
  return `${(min / 1440).toFixed(1)}d`;
};
export const timeAgo = (iso) => {
  const m = (Date.now() - new Date(iso)) / 60000;
  if (m < 1) return "just now";
  if (m < 60) return `${Math.floor(m)}m ago`;
  if (m < 1440) return `${Math.floor(m / 60)}h ago`;
  return `${Math.floor(m / 1440)}d ago`;
};

export const Skeleton = ({ className = "h-4 w-full" }) => <div className={`animate-pulse rounded bg-white/5 ${className}`} />;

export function EmptyState({ title, hint, action }) {
  return (
    <div className="flex flex-col items-center gap-2 py-12 text-center">
      <Inbox className="text-slate-600" size={36} />
      <p className="font-medium">{title}</p>
      {hint && <p className="max-w-sm text-sm text-muted">{hint}</p>}
      {action}
    </div>
  );
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/60 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={`card my-8 w-full ${wide ? "max-w-3xl" : "max-w-lg"} p-6`}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded p-1 hover:bg-white/10"><X size={18} /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Confirm({ title, message, confirmLabel = "Confirm", danger, onConfirm, onClose }) {
  return (
    <Modal title={title} onClose={onClose}>
      <p className="mb-5 text-sm text-slate-300">{message}</p>
      <div className="flex justify-end gap-2">
        <button className="btn-ghost" onClick={onClose}>Cancel</button>
        <button className={danger ? "btn-danger" : "btn-primary"} onClick={onConfirm}>{confirmLabel}</button>
      </div>
    </Modal>
  );
}

export const Field = ({ label, error, children }) => (
  <div><label className="label">{label}</label>{children}{error && <p className="err">{error}</p>}</div>
);
