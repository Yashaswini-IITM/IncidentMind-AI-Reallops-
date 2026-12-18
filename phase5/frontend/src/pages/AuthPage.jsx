import { useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { Brain } from "lucide-react";
import { useAuth } from "../AuthContext";
import { errMsg, fieldErrors } from "../api";
import { useToast } from "../components/Toast";
import { Field } from "../components/ui";

export default function AuthPage({ mode }) {
  const isLogin = mode === "login";
  const [params] = useSearchParams();
  const { user, login, register } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const demo = params.get("demo") === "1";
  const [f, setF] = useState({ name: "", organization_name: "", email: demo ? "admin@demo.io" : "", password: demo ? "Demo@1234" : "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  if (user) return <Navigate to="/dashboard" replace />;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErrors({});
    try {
      if (isLogin) await login(f.email, f.password); else await register(f);
      nav("/dashboard");
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errMsg(err));
    } finally { setBusy(false); }
  };

  return (
    <div className="grid min-h-screen place-items-center p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-4 p-6" noValidate>
        <Link to="/" className="flex items-center justify-center gap-2 font-semibold"><Brain className="text-primary" /> IncidentMind <span className="text-accent">AI</span></Link>
        <h1 className="text-center text-xl font-semibold">{isLogin ? "Log in to your workspace" : "Create your workspace"}</h1>
        {demo && <p className="rounded-lg bg-primary/10 p-2 text-center text-xs text-violet-200">Demo accounts: admin@demo.io, engineer@demo.io or viewer@demo.io (password Demo@1234). Run the seed script first.</p>}
        {!isLogin && <>
          <Field label="Your name" error={errors.name}><input className="input" value={f.name} onChange={set("name")} autoComplete="name" /></Field>
          <Field label="Organization name" error={errors.organization_name}><input className="input" value={f.organization_name} onChange={set("organization_name")} /></Field>
        </>}
        <Field label="Email" error={errors.email}><input className="input" type="email" value={f.email} onChange={set("email")} autoComplete="email" /></Field>
        <Field label="Password" error={errors.password}><input className="input" type="password" value={f.password} onChange={set("password")} autoComplete={isLogin ? "current-password" : "new-password"} /></Field>
        <button className="btn-primary w-full" disabled={busy}>{busy ? "Please wait…" : isLogin ? "Log in" : "Create account"}</button>
        <p className="text-center text-sm text-muted">
          {isLogin ? <>New here? <Link className="text-accent" to="/register">Create an account</Link></> : <>Already registered? <Link className="text-accent" to="/login">Log in</Link></>}
        </p>
      </form>
    </div>
  );
}
