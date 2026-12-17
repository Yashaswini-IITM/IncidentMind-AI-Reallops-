import { useState } from "react";
import api, { errMsg, fieldErrors } from "../api";
import { useToast } from "./Toast";
import { Field, Modal } from "./ui";

export default function ResolveModal({ incident, onClose, onResolved }) {
  const toast = useToast();
  const [f, setF] = useState({ root_cause: incident.root_cause || "", successful_resolution: incident.successful_resolution || "", troubleshooting_steps: incident.troubleshooting_steps || "", failed_attempts: incident.failed_attempts || "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErrors({});
    try {
      const r = await api.post(`/incidents/${incident.id}/resolve`, f);
      toast.success(`${incident.incident_id} resolved`); onResolved(r.data.incident);
    } catch (err) { setErrors(fieldErrors(err)); toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  const rows = [["root_cause", "Verified root cause", "What actually caused it?", 2], ["successful_resolution", "Successful resolution", "What fixed it?", 2], ["troubleshooting_steps", "Troubleshooting steps taken (optional)", "", 3], ["failed_attempts", "What did not work (optional)", "", 2]];
  return (
    <Modal title={`Resolve ${incident.incident_id}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <p className="text-sm text-muted">Record what you learned. This becomes the history future responders will rely on.</p>
        {rows.map(([k, label, ph, r]) => <Field key={k} label={label} error={errors[k]}><textarea className="input" rows={r} placeholder={ph} value={f[k]} onChange={set(k)} /></Field>)}
        <div className="flex justify-end gap-2"><button type="button" className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy}>{busy ? "Saving…" : "Mark resolved"}</button></div>
      </form>
    </Modal>
  );
}
