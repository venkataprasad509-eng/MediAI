import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { Ambulance, Brain, CalendarCheck, FileText, Pill, Video } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useEffect, useState } from "react";
import { authAPI, appointmentsAPI, doctorsAPI, pharmacyAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/dashboard")({
  head: () => ({
    meta: [
      { title: "Your health snapshot — MediConnect" },
      {
        name: "description",
        content:
          "See upcoming appointments, recent prescriptions and your current health risk score.",
      },
      { property: "og:title", content: "Your health snapshot — MediConnect" },
      {
        property: "og:description",
        content: "Appointments, prescriptions and risk score in one dashboard.",
      },
    ],
  }),
  component: Dashboard,
});

const quickActions = [
  { to: "/symptom-check", label: "AI symptom check", icon: Brain },
  { to: "/doctors", label: "Book a doctor", icon: CalendarCheck },
  { to: "/pharmacy", label: "Order medicine", icon: Pill },
] as const;

function Dashboard() {
  const [user, setUser] = useState<any>(null);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [prescriptions, setPrescriptions] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const navigate = useNavigate();
  const risk = 34;

  useEffect(() => {
    const loadDashboardData = async () => {
      try {
        const token = localStorage.getItem("access_token");
        if (!token) {
          toast.error("Please log in to continue");
          navigate({ to: "/login" });
          return;
        }

        // Load user data — /api/auth/me returns { user: {...}, message }
        const userData = await authAPI.getCurrentUser();
        setUser(userData.user || userData);

        // Load appointments
        try {
          const appointmentsData = await appointmentsAPI.myAppointments();
          // Backend returns { appointments: [], total_count, has_more }
          setAppointments((appointmentsData.appointments ?? appointmentsData).slice(0, 3));
        } catch (err: any) {
          console.error('Failed to load appointments:', err.message);
        }

        // Load prescriptions
        try {
          const prescriptionsData = await pharmacyAPI.myOrders();
          // Backend returns raw array for orders
          setPrescriptions((Array.isArray(prescriptionsData) ? prescriptionsData : prescriptionsData.orders ?? []).slice(0, 3));
        } catch (err: any) {
          console.error('Failed to load prescriptions:', err.message);
        }
      } catch (error: any) {
        console.error('Dashboard load error:', error.message);
        if (error.message?.includes('401') || error.message?.includes('Unauthorized') || error.message?.includes('Missing authentication')) {
          toast.error('Session expired. Please log in again.');
          localStorage.removeItem('access_token');
          localStorage.removeItem('user');
          navigate({ to: '/login' });
        } else {
          toast.error(error.message || 'Failed to load dashboard');
        }
      } finally {
        setIsLoading(false);
      }
    };

    loadDashboardData();
  }, [navigate]);

  if (isLoading) {
    return (
      <AppShell>
        <div className="flex items-center justify-center min-h-[60vh]">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto"></div>
            <p className="mt-4 text-muted-foreground">Loading your dashboard...</p>
          </div>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <section className="surface-card hero-gradient p-6">
        <h1 className="text-2xl">Hi {user?.full_name || user?.email?.split('@')[0] || 'there'}, here's your health snapshot</h1>
        <p className="mt-1 text-sm text-muted-foreground">Last updated today, {new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {[
            ["Blood pressure", "118/76"],
            ["Fasting sugar", "94 mg/dL"],
            ["Resting HR", "68 bpm"],
          ].map(([label, value]) => (
            <span
              key={label}
              className="rounded-full border border-border bg-surface px-3 py-1.5 text-xs text-muted-foreground"
            >
              {label} <span className="data-num font-semibold text-foreground">{value}</span>
            </span>
          ))}
        </div>
      </section>

      <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {quickActions.map((a) => (
          <Link key={a.to} to={a.to} className="surface-card lift-on-hover p-5">
            <span className="grid size-10 place-items-center rounded-lg bg-primary/10 text-primary">
              <a.icon size={20} strokeWidth={1.75} />
            </span>
            <p className="mt-4 font-display text-sm font-semibold">{a.label}</p>
          </Link>
        ))}
        <Link
          to="/emergency"
          className="surface-card animate-pulse-ring flex flex-col justify-between border-emergency/40 bg-emergency p-5 text-emergency-foreground"
        >
          <Ambulance size={22} strokeWidth={1.75} />
          <p className="mt-4 font-display text-sm font-semibold">Emergency SOS</p>
        </Link>
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="lg:col-span-2">
          <h2 className="text-lg">Upcoming appointments</h2>
          <div className="mt-3 space-y-3">
            {appointments.length > 0 ? (
              appointments.map((a) => (
                <article
                  key={a.id}
                  className="surface-card flex flex-wrap items-center gap-4 p-4 lift-on-hover"
                >
                  <span className="grid size-12 place-items-center rounded-full bg-primary/10 font-display font-semibold text-primary">
                    {a.doctor_name
                      ?.split(" ")
                      .map((n: string) => n[0])
                      .join("") || "DR"}
                  </span>
                  <div>
                    <p className="font-display text-sm font-semibold">{a.doctor_name || "Doctor"}</p>
                    <p className="text-xs text-muted-foreground">
                      {a.consultation_type || "video"} · {a.status}
                    </p>
                  </div>
                  <p className="data-num ml-auto text-sm">
                    {new Date(a.appointment_date + "T00:00:00").toLocaleDateString('en-US', {
                      month: 'short',
                      day: 'numeric',
                    })}{a.time_slot ? ` · ${a.time_slot}` : ""}
                  </p>
                  <button
                    disabled={!a.meeting_url}
                    onClick={() => {
                      if (a.meeting_url) {
                        window.open(a.meeting_url, "_blank", "noopener,noreferrer");
                      }
                    }}
                    className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-muted disabled:text-muted-foreground"
                  >
                    <Video size={18} strokeWidth={1.75} /> {a.meeting_url ? "Join call" : "Link pending"}
                  </button>
                </article>
              ))
            ) : (
              <div className="surface-card p-8 text-center">
                <CalendarCheck size={48} strokeWidth={1.5} className="mx-auto text-muted-foreground opacity-50" />
                <p className="mt-4 text-sm text-muted-foreground">No upcoming appointments</p>
                <Link to="/doctors" className="mt-2 inline-block text-sm font-medium text-primary">
                  Book an appointment
                </Link>
              </div>
            )}
          </div>

          <h2 className="mt-8 text-lg">Recent prescriptions</h2>
          <div className="mt-3 space-y-3">
            {prescriptions.length > 0 ? (
              prescriptions.map((p) => (
                <article key={p.id} className="surface-card flex items-center gap-4 p-4">
                  <FileText size={20} strokeWidth={1.75} className="text-primary" />
                  <div>
                    <p className="text-sm font-medium">{p.medication_name || "Prescription"}</p>
                    <p className="text-xs text-muted-foreground">
                      {p.status} · {new Date(p.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <Link to="/pharmacy" className="ml-auto text-sm font-medium text-primary">
                    View
                  </Link>
                </article>
              ))
            ) : (
              <div className="surface-card p-8 text-center">
                <Pill size={48} strokeWidth={1.5} className="mx-auto text-muted-foreground opacity-50" />
                <p className="mt-4 text-sm text-muted-foreground">No recent prescriptions</p>
                <Link to="/pharmacy" className="mt-2 inline-block text-sm font-medium text-primary">
                  Browse pharmacy
                </Link>
              </div>
            )}
          </div>
        </section>

        <section>
          <h2 className="text-lg">Health risk</h2>
          <div className="surface-card mt-3 flex flex-col items-center p-6">
            <div
              className="grid size-36 place-items-center rounded-full"
              style={{
                background: `conic-gradient(var(--color-success) ${risk * 3.6}deg, var(--color-surface-alt) 0)`,
              }}
            >
              <div className="grid size-28 place-items-center rounded-full bg-surface">
                <span className="data-num text-3xl font-semibold">{risk}</span>
                <span className="text-xs text-muted-foreground">low risk</span>
              </div>
            </div>
            <p className="mt-4 text-center text-sm text-muted-foreground">
              Based on your last logged vitals from 28 Aug.
            </p>
            <button className="mt-4 w-full rounded-lg border border-border py-2.5 text-sm font-medium transition hover:bg-surface-alt active:scale-[0.98]">
              Update vitals
            </button>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
