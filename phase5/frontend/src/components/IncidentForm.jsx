import { useEffect, useState } from "react";
import api, { errMsg, fieldErrors } from "../api";
import { useToast } from "./Toast";
import { ENVIRONMENTS, Field, Modal, SEVERITIES, STATUSES } from "./ui";

const TEXT = [["description", "Description", 3], ["error_messages", "Error messages", 3], ["logs", "Relevant logs (secrets are not needed — redact them)", 4], ["symptoms", "Symptoms", 2], ["business_impact", "Business impact", 2]];
const EDIT_ONLY = [["root_cause", "Root cause", 2], ["troubleshooting_steps", "Troubleshooting steps", 3], ["failed_attempts", "Failed resolution attempts", 2], ["successful_resolution", "Successful resolution", 2]];

export default function IncidentForm({ incident, onClose, onSaved }) {
  const toast = useToast();
  const editing = !!incident;
  const [services, setServices] = useState([]);
  const [users, setUsers] = useState([]);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState(() => ({
    title: "", service: "", environment: "production", severity: "P3", status: "Open", assigned_to: "",
    description: "", error_messages: "", logs: "", symptoms: "", business_impact: "",
    root_cause: "", troubleshooting_steps: "", failed_attempts: "", successful_resolution: "",
    ...(incident ? { ...incident, assigned_to: incident.assigned_to || "" } : {}),
  }));
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    api.get("/services").then((r) => { setServices(r.data.items); if (!editing && r.data.items[0]) setF((s) => ({ ...s, service: r.data.items[0].name })); });
    api.get("/users").then((r) => setUsers(r.data.items));
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErrors({});
    const payload = { ...f, assigned_to: f.assigned_to || null };
    ["id", "incident_id", "assignee", "created_at", "updated_at", "acknowledged_at", "resolved_at", "org_id", "number", "created_by", "runbooks", "postmortem_id"].forEach((k) => delete payload[k]);
    try {
      if (editing) {
        if (payload.status === "Resolved" && incident.status !== "Resolved") delete payload.status; // use Resolve action
        const r = await api.put(`/incidents/${incident.id}`, payload);
        toast.success("Incident updated"); onSaved(r.data.incident);
      } else {
        delete payload.status;
        const r = await api.post("/incidents", payload);
        toast.success(`${r.data.incident.incident_id} created`); onSaved(r.data.incident);
      }
    } catch (err) { setErrors(fieldErrors(err)); toast.error(errMsg(err)); } finally { setBusy(false); }
  };

  const area = ([k, label, rows]) => (
    <Field key={k} label={label} error={errors[k]}><textarea className="input" rows={rows} value={f[k] || ""} onChange={set(k)} /></Field>
  );
  const statusOptions = editing ? STATUSES.filter((s) => s !== "Resolved" || incident.status === "Resolved") : [];

  return (
    <Modal title={editing ? `Edit ${incident.incident_id}` : "Create incident"} onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <Field label="Title" error={errors.title}><input className="input" value={f.title} onChange={set("title")} autoFocus /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Affected service" error={errors.service}><select className="input" value={f.service} onChange={set("service")}>{services.map((s) => <option key={s.id}>{s.name}</option>)}</select></Field>
          <Field label="Environment" error={errors.environment}><select className="input" value={f.environment} onChange={set("environment")}>{ENVIRONMENTS.map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Severity" error={errors.severity}><select className="input" value={f.severity} onChange={set("severity")}>{SEVERITIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
          <Field label="Assigned engineer" error={errors.assigned_to}><select className="input" value={f.assigned_to} onChange={set("assigned_to")}><option value="">Unassigned</option>{users.filter((u) => u.role !== "viewer").map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</select></Field>
          {editing && <Field label="Status" error={errors.status}><select className="input" value={f.status} onChange={set("status")}>{statusOptions.map((s) => <option key={s}>{s}</option>)}</select></Field>}
        </div>
        {TEXT.map(area)}
        {editing && EDIT_ONLY.map(area)}
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? "Saving…" : editing ? "Save changes" : "Create incident"}</button>
        </div>
      </form>
    </Modal>
  );
}
