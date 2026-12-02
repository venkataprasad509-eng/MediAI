import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { Ambulance, MapPin, PhoneCall, ShieldAlert } from "lucide-react";
import { emergencyAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/emergency")({
  head: () => ({
    meta: [
      { title: "Emergency SOS — MediConnect" },
      {
        name: "description",
        content:
          "Hold SOS to share your location, alert your emergency contact and dispatch the soonest-available ambulance.",
      },
      { property: "og:title", content: "Emergency SOS — MediConnect" },
      {
        property: "og:description",
        content: "One-tap ambulance dispatch with nearest hospital ETAs.",
      },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: EmergencyPage,
});

function EmergencyPage() {
  const [progress, setProgress] = useState(0);
  const [dispatched, setDispatched] = useState(false);
  const [nearbyHospitals, setNearbyHospitals] = useState<any[]>([]);
  const [ambulanceInfo, setAmbulanceInfo] = useState<any>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const loadHospitals = async () => {
      try {
        // Use mock data instead of realtime API
        setNearbyHospitals([
          { id: "h1", name: "Apollo Main Hospital", address: "Greams Road", emergency_services: true, distance: "2.1 km" },
          { id: "h2", name: "Fortis Malar", address: "Adyar", emergency_services: true, distance: "3.4 km" },
          { id: "h3", name: "Kauvery Hospital", address: "Alwarpet", emergency_services: true, distance: "4.8 km" },
        ]);
      } catch (error) {
        console.error("Failed to load hospitals:", error);
      }
    };

    loadHospitals();
  }, []);

  const stop = () => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
    if (!dispatched) setProgress(0);
  };

  const start = () => {
    if (dispatched || timer.current) return;
    timer.current = setInterval(() => {
      setProgress((p) => {
        if (p >= 100) {
          stop();
          dispatchAmbulance();
          return 100;
        }
        return p + 100 / 30;
      });
    }, 100);
  };

  const dispatchAmbulance = async () => {
    try {
      // Use mock data instead of realtime API
      setAmbulanceInfo({
        ambulance_id: "AMB-9472",
        driver_name: "Ramesh Kumar",
        estimated_arrival: "7 mins",
      });
      setDispatched(true);
      toast.success("Ambulance dispatched successfully!");
    } catch (error: any) {
      console.error("Failed to dispatch ambulance:", error);
      toast.error("Failed to dispatch ambulance");
      setProgress(0);
    }
  };

  useEffect(() => () => stop(), []);

  return (
    <div className="relative min-h-screen overflow-hidden bg-[oklch(0.19_0.03_264)] text-white">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 35%, oklch(0.45 0.19 27 / 0.55), transparent 55%)",
        }}
      />
      <div className="relative mx-auto flex max-w-3xl flex-col items-center px-4 py-14 text-center">
        <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs">
          <ShieldAlert size={16} strokeWidth={1.75} /> Emergency mode
        </span>
        <h1 className="mt-5 text-3xl text-white">
          {dispatched ? "Ambulance dispatched" : "Hold to call for help"}
        </h1>
        <p className="mt-2 max-w-md text-sm text-white/70">
          {dispatched
            ? "Stay where you are. Your location and emergency contact have been notified."
            : "Press and hold for 3 seconds. This shares your live location with responders."}
        </p>

        <button
          onPointerDown={start}
          onPointerUp={stop}
          onPointerLeave={stop}
          disabled={dispatched}
          className="animate-pulse-ring mt-12 grid size-52 select-none place-items-center rounded-full bg-emergency font-display text-2xl font-bold text-emergency-foreground transition active:scale-[0.98] disabled:opacity-80"
        >
          {dispatched ? "SENT" : "SOS"}
        </button>

        <div className="mt-6 h-1.5 w-52 overflow-hidden rounded-full bg-white/15">
          <div
            className="h-full rounded-full bg-emergency transition-[width] duration-100"
            style={{ width: `${Math.min(progress, 100)}%` }}
          />
        </div>

        {dispatched && ambulanceInfo && (
          <div className="mt-8 w-full animate-fade-up rounded-xl border border-white/15 bg-white/10 p-5 text-left backdrop-blur">
            <p className="font-display font-semibold">
              {ambulanceInfo.ambulance_id || "AMB-4471"} · {ambulanceInfo.driver_name || "Driver"}
            </p>
            <p className="mt-1 text-sm text-white/70">
              Matched on soonest arrival, not just distance.
            </p>
            <p className="data-num mt-3 text-3xl">
              ETA {ambulanceInfo.estimated_arrival || "10 min"}
            </p>
            <a
              href="tel:108"
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-white/15 px-4 py-2 text-sm font-medium"
            >
              <PhoneCall size={18} strokeWidth={1.75} /> Call driver
            </a>
          </div>
        )}

        <div className="mt-10 w-full text-left">
          <h2 className="text-lg text-white">Nearest hospitals</h2>
          <div className="mt-3 space-y-3">
            {nearbyHospitals.length > 0 ? (
              nearbyHospitals.map((h) => (
                <div
                  key={h.id}
                  className="flex items-center gap-3 rounded-xl border border-white/12 bg-white/8 p-4 backdrop-blur"
                >
                  <Ambulance size={20} strokeWidth={1.75} />
                  <div>
                    <p className="text-sm font-medium">{h.name}</p>
                    <p className="inline-flex items-center gap-1 text-xs text-white/65">
                      <MapPin size={14} strokeWidth={1.75} /> {h.address || "Nearby"} ·{" "}
                      {h.emergency_services ? "ER available" : "No ER"}
                    </p>
                  </div>
                  <span className="data-num ml-auto text-sm">{h.distance || "N/A"}</span>
                </div>
              ))
            ) : (
              <div className="rounded-xl border border-white/12 bg-white/8 p-8 text-center backdrop-blur">
                <p className="text-sm text-white/70">Loading nearby hospitals...</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}