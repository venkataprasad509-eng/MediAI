import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { authAPI } from "@/lib/api";
import {
  Ambulance,
  Brain,
  HeartPulse,
  Pill,
  ShieldCheck,
  Stethoscope,
  Video,
} 
from "lucide-react";
import heroImage from "@/assets/hero-telehealth.jpg";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "MediConnect — Doctors, AI triage and emergency care in one app" },
      {
        name: "description",
        content:
          "Consult verified doctors by video, triage symptoms with AI, order medicine and trigger an ambulance SOS — all from MediConnect.",
      },
      { property: "og:title", content: "MediConnect — Care that reaches you first" },
      {
        property: "og:description",
        content:
          "Verified doctors, AI symptom triage, medicine delivery and one-tap emergency response.",
      },
    ],
  }),
  component: Landing,
});

const features = [
  {
    icon: Brain,
    title: "AI symptom triage",
    body: "A guided chat that grades urgency and points you to the right specialist.",
  },
  {
    icon: Video,
    title: "Video consultations",
    body: "Meet verified doctors in a secure room with report sharing built in.",
  },
  {
    icon: Pill,
    title: "Medicine delivery",
    body: "Order prescribed medicine and follow it from packed to delivered.",
  },
  {
    icon: Ambulance,
    title: "One-tap emergency",
    body: "Hold SOS to share your location and dispatch the soonest ambulance.",
  },
  {
    icon: HeartPulse,
    title: "Risk prediction",
    body: "Log your vitals and get a diabetes, cardiac and general risk score.",
  },
  {
    icon: ShieldCheck,
    title: "Records vault",
    body: "Prescriptions, lab reports and consultation notes on one timeline.",
  },
];

function Landing() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    setIsLoggedIn(!!localStorage.getItem("access_token"));
  }, []);

  const handleLogout = () => {
    authAPI.logout();
    setIsLoggedIn(false);
  };

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-40 border-b border-border bg-surface/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4">
          <span className="grid size-9 place-items-center rounded-lg bg-primary text-primary-foreground">
            <HeartPulse size={20} strokeWidth={1.75} />
          </span>
          <span className="font-display text-lg font-semibold">MediConnect</span>
          <nav className="ml-auto flex items-center gap-2">
            {!isLoggedIn ? (
              <Link
                to="/login"
                className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition hover:bg-surface-alt"
              >
                Log in
              </Link>
            ) : (
              <button
                onClick={handleLogout}
                className="rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition hover:bg-surface-alt"
              >
                Log out
              </button>
            )}
            <Link
              to="/dashboard"
              className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition active:scale-[0.98]"
            >
              {isLoggedIn ? "Dashboard" : "Get started"}
            </Link>
          </nav>
        </div>
      </header>

      <section className="hero-gradient">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:grid-cols-2 md:py-24">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
              <ShieldCheck size={16} strokeWidth={1.75} /> Verified doctors · 24/7 emergency desk
            </span>
            <h1 className="mt-5 text-4xl md:text-5xl">
              Care that reaches you before the waiting room does.
            </h1>
            <p className="mt-4 max-w-lg text-muted-foreground">
              Triage your symptoms with AI, book a verified doctor in minutes, get medicine at your
              door, and call an ambulance with a single hold of a button.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link
                to="/symptom-check"
                className="rounded-lg bg-primary px-5 py-3 text-sm font-medium text-primary-foreground transition active:scale-[0.98]"
              >
                Check my symptoms
              </Link>
              <Link
                to="/doctors"
                className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface px-5 py-3 text-sm font-medium transition hover:bg-surface-alt active:scale-[0.98]"
              >
                <Stethoscope size={18} strokeWidth={1.75} /> Find a doctor
              </Link>
            </div>
            <dl className="mt-10 grid max-w-md grid-cols-3 gap-4">
              {[
                ["1,200+", "verified doctors"],
                ["4 min", "median consult wait"],
                ["8 min", "average ambulance ETA"],
              ].map(([value, label]) => (
                <div key={label}>
                  <dt className="data-num text-xl font-semibold text-primary">{value}</dt>
                  <dd className="text-xs text-muted-foreground">{label}</dd>
                </div>
              ))}
            </dl>
          </div>
          <img
            src={heroImage}
            alt="A patient speaking with a doctor during a video consultation"
            width={1280}
            height={960}
            className="rounded-2xl border border-border bg-surface shadow-[var(--shadow-lift)]"
          />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16">
        <h2 className="text-2xl">Everything a clinic does, minus the queue</h2>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => (
            <article key={f.title} className="surface-card lift-on-hover p-5">
              <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary">
                <f.icon size={20} strokeWidth={1.75} />
              </span>
              <h3 className="mt-4 text-base">{f.title}</h3>
              <p className="mt-1.5 text-sm text-muted-foreground">{f.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-20">
        <div className="surface-card flex flex-col items-start gap-4 bg-primary p-8 text-primary-foreground md:flex-row md:items-center">
          <div>
            <h2 className="text-2xl text-primary-foreground">In an emergency, seconds decide.</h2>
            <p className="mt-2 text-sm opacity-90">
              Hold the SOS button — we share your location, alert your emergency contact and match
              the soonest-available ambulance.
            </p>
          </div>
          <Link
            to="/emergency"
            className="ml-auto inline-flex items-center gap-2 rounded-lg bg-emergency px-5 py-3 text-sm font-semibold text-emergency-foreground transition active:scale-[0.98]"
          >
            <Ambulance size={20} strokeWidth={1.75} /> Open emergency
          </Link>
        </div>
      </section>

      <footer className="border-t border-border py-8 text-center text-xs text-muted-foreground">
        MediConnect is a demo product. It does not provide medical diagnosis.
      </footer>
    </div>
  );
}