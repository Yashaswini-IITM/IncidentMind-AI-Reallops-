import { Link } from "react-router-dom";
import { Brain, History, ShieldCheck, Timer, Siren, Search, CheckCircle2 } from "lucide-react";

const features = [
  [Brain, "Persistent incident memory", "Every incident, root cause and fix is kept as organizational knowledge instead of living in someone's head."],
  [History, "Learns from every resolution", "Verified outcomes feed future recommendations through memory updates and feedback ranking."],
  [ShieldCheck, "Human approval first", "AI suggests, engineers decide. Nothing touches production without a person approving it."],
  [Timer, "Faster resolution", "Start from what already worked, and skip what already failed."],
];
const steps = [
  [Siren, "Report", "Log an incident with its errors, symptoms and affected service."],
  [Search, "Recall", "Find similar past incidents and their verified root causes."],
  [CheckCircle2, "Resolve", "Capture the real cause and fix so the next responder starts ahead."],
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-navy">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <div className="flex items-center gap-2 font-semibold"><Brain className="text-primary" /> IncidentMind <span className="text-accent">AI</span></div>
        <nav className="flex items-center gap-2">
          <Link to="/login" className="btn-ghost">Log in</Link>
          <Link to="/register" className="btn-primary">Get started</Link>
        </nav>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:grid-cols-2">
        <div>
          <h1 className="text-4xl font-bold leading-tight sm:text-5xl">Resolve incidents faster with AI that remembers.</h1>
          <p className="mt-4 max-w-lg text-lg text-muted">Every incident remembered. Every resolution smarter. IncidentMind turns your incident history into a searchable memory your whole team can use.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/register" className="btn-primary px-6 py-3">Get started</Link>
            <Link to="/login?demo=1" className="btn-ghost px-6 py-3">Explore demo</Link>
          </div>
        </div>
        <div className="card p-5">
          <p className="mb-3 text-xs text-muted">Sample incident (synthetic)</p>
          {[["P1", "Payment API returning HTTP 503", "text-red-300"], ["P2", "Redis cache unavailable", "text-amber-300"], ["P3", "Message queue backlog", "text-cyan-300"]].map(([s, t, c], i) => (
            <div key={s} className="mb-2 flex items-center gap-3 rounded-lg border border-line bg-navy p-3" style={{ animation: `pulse 2.4s ${i * 0.4}s infinite` }}>
              <span className={`text-xs font-bold ${c}`}>{s}</span><span className="text-sm">{t}</span>
              <span className="ml-auto text-xs text-success">Resolved earlier · reusable</span>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-4 py-12 md:grid-cols-2">
        <div className="card p-6"><h2 className="mb-2 text-xl font-semibold">The problem</h2><p className="text-muted">Teams re-investigate failures that already happened. Tickets are stored but never learned from, and the engineer who fixed it last time is on holiday.</p></div>
        <div className="card p-6"><h2 className="mb-2 text-xl font-semibold">The solution</h2><p className="text-muted">A shared memory of causes, fixes and failed attempts, organized by service, so every responder starts from what the team already knows.</p></div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-12">
        <h2 className="mb-6 text-2xl font-semibold">Built for on-call teams</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map(([Icon, t, d]) => (
            <div key={t} className="card p-5"><Icon className="mb-3 text-primary" size={22} /><h3 className="mb-1 font-medium">{t}</h3><p className="text-sm text-muted">{d}</p></div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-12">
        <h2 className="mb-6 text-2xl font-semibold">How it works</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {steps.map(([Icon, t, d], i) => (
            <div key={t} className="card p-5"><Icon className="mb-3 text-accent" size={22} /><h3 className="mb-1 font-medium">{i + 1}. {t}</h3><p className="text-sm text-muted">{d}</p></div>
          ))}
        </div>
      </section>

      <footer className="border-t border-line py-8 text-center text-sm text-muted">IncidentMind AI · Hackathon build · Demo data is synthetic</footer>
    </div>
  );
}
