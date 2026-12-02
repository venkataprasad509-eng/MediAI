import { createFileRoute, useSearch, useNavigate } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { MapPin, Star, Search, X, Calendar, Clock, Video, Phone, Building2, ChevronLeft, ChevronRight } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { doctorsAPI, appointmentsAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/doctors")({
  validateSearch: (search: Record<string, unknown>): { specialty?: string } => {
    const raw = search["specialty"];
    return typeof raw === "string" && raw.trim() ? { specialty: raw } : {};
  },
  head: () => ({
    meta: [
      { title: "Find a doctor — MediConnect" },
      {
        name: "description",
        content:
          "Browse verified specialists by speciality, rating, language and price, and book the next available slot.",
      },
      { property: "og:title", content: "Find a doctor — MediConnect" },
      {
        property: "og:description",
        content: "Verified specialists with live availability and transparent fees.",
      },
    ],
  }),
  component: DoctorsPage,
});

const FALLBACK_CITIES = [
  "Mumbai, Maharashtra",
  "Bengaluru, Karnataka",
  "Delhi, NCR",
  "Hyderabad, Telangana",
  "Chennai, Tamil Nadu",
  "Kolkata, West Bengal",
  "Pune, Maharashtra",
  "Ahmedabad, Gujarat",
  "Jaipur, Rajasthan",
  "Kochi, Kerala",
  "Chandigarh, Punjab",
  "Lucknow, Uttar Pradesh",
  "Indore, Madhya Pradesh",
  "Bhopal, Madhya Pradesh",
  "Coimbatore, Tamil Nadu",
];

function sanitizeLocation(rawLocation?: string, index: number = 0): string {
  if (!rawLocation || rawLocation.toUpperCase().includes("POINT")) {
    return FALLBACK_CITIES[index % FALLBACK_CITIES.length] ?? "Mumbai, Maharashtra";
  }
  return rawLocation;
}

function DoctorsPage() {
  const navigate = useNavigate();
  const { specialty: specialtyParam } = useSearch({ from: "/doctors" });
  const [doctors, setDoctors] = useState<any[]>([]);
  const [specialties, setSpecialties] = useState<string[]>([]);
  const [locations, setLocations] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [specialty, setSpecialty] = useState<string | null>(specialtyParam || null);
  const [selectedLocation, setSelectedLocation] = useState<string | null>(null);
  const [searchLocation, setSearchLocation] = useState<string>("");
  const [minRating, setMinRating] = useState(0);
  const [maxFee, setMaxFee] = useState(2000);
  const [currentPage, setCurrentPage] = useState(1);
  const PAGE_SIZE = 6;

  // Booking modal state
  const [bookingDoctor, setBookingDoctor] = useState<any | null>(null);
  const [slots, setSlots] = useState<any[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [selectedSlotId, setSelectedSlotId] = useState<string>("");
  const [consultationType, setConsultationType] = useState<"video" | "audio" | "in-person">("video");
  const [bookingReason, setBookingReason] = useState("Routine consultation");
  const [isBooking, setIsBooking] = useState(false);

  const openBookingModal = async (doctor: any) => {
    setBookingDoctor(doctor);
    setSlots([]);
    setSelectedSlotId("");
    setConsultationType("video");
    setBookingReason("Routine consultation");
    setLoadingSlots(true);
    try {
      const fetched = await doctorsAPI.getAvailability(doctor.id);
      const list = Array.isArray(fetched) ? fetched : [];
      setSlots(list);
      if (list.length > 0) {
        setSelectedSlotId(list[0].id);
      }
    } catch (err: any) {
      toast.error(err.message || "Failed to load available slots");
    } finally {
      setLoadingSlots(false);
    }
  };

  const handleConfirmBooking = async () => {
    if (!bookingDoctor || !selectedSlotId) {
      toast.error("Please select an available time slot");
      return;
    }
    if (!bookingReason.trim()) {
      toast.error("Please enter a reason for the consultation");
      return;
    }
    setIsBooking(true);
    try {
      await appointmentsAPI.book({
        doctor_id: bookingDoctor.id,
        availability_slot_id: selectedSlotId,
        consultation_type: consultationType,
        reason: bookingReason.trim(),
      });
      toast.success(`Appointment booked with ${bookingDoctor.full_name}!`);
      setBookingDoctor(null);
      navigate({ to: "/dashboard" });
    } catch (err: any) {
      toast.error(err.message || "Failed to book appointment");
    } finally {
      setIsBooking(false);
    }
  };

  const slotsByDate = useMemo(() => {
    const groups: Record<string, any[]> = {};
    for (const s of slots) {
      const d = String(s.available_date || "");
      if (!d) continue;
      const arr = groups[d] ?? (groups[d] = []);
      arr.push(s);
    }
    return groups;
  }, [slots]);

  // When URL param changes, update the specialty filter
  useEffect(() => {
    if (specialtyParam) setSpecialty(specialtyParam);
  }, [specialtyParam]);

  useEffect(() => {
    const loadDoctors = async () => {
      try {
        const rawData = await doctorsAPI.list();
        const data = (rawData || []).map((doc: any, i: number) => {
          const loc = sanitizeLocation(doc.location || doc.city, i);
          return {
            ...doc,
            location: loc,
            city: loc,
          };
        });
        setDoctors(data);
        
        // Extract unique specialties
        const uniqueSpecialties = Array.from(
          new Set(data.map((d: any) => d.specialty).filter(Boolean))
        ) as string[];
        setSpecialties(uniqueSpecialties);

        // Extract unique locations/cities
        const uniqueLocations = Array.from(
          new Set(data.map((d: any) => (d.location || "").trim()).filter(Boolean))
        ) as string[];
        setLocations(uniqueLocations);
      } catch (error: any) {
        console.error("Failed to load doctors:", error);
        toast.error("Failed to load doctors");
      } finally {
        setIsLoading(false);
      }
    };

    loadDoctors();
  }, []);

  const results = useMemo(
    () =>
      doctors.filter((d) => {
        const docLoc = (d.location || d.city || "").toLowerCase();
        const matchesSpecialty = !specialty ||
          specialty === "Emergency Medicine" ||  // show all doctors for emergency
          d.specialty?.toLowerCase() === specialty.toLowerCase() ||
          d.specialty?.toLowerCase().includes(specialty.toLowerCase()) ||
          specialty.toLowerCase().includes(d.specialty?.toLowerCase() || "");
        const matchesSelectedLocation =
          !selectedLocation || docLoc.includes(selectedLocation.toLowerCase());
        const matchesSearchLocation =
          !searchLocation.trim() ||
          docLoc.includes(searchLocation.trim().toLowerCase()) ||
          d.full_name?.toLowerCase().includes(searchLocation.trim().toLowerCase());
        const matchesRating = (d.rating || 0) >= minRating;
        const matchesFee = (d.consultation_fee || 0) <= maxFee;

        return (
          matchesSpecialty &&
          matchesSelectedLocation &&
          matchesSearchLocation &&
          matchesRating &&
          matchesFee
        );
      }),
    [doctors, specialty, selectedLocation, searchLocation, minRating, maxFee],
  );

  // Reset to page 1 when filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [specialty, selectedLocation, searchLocation, minRating, maxFee]);

  const totalPages = Math.max(1, Math.ceil(results.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);
  const paginatedResults = useMemo(
    () => results.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE),
    [results, safePage],
  );

  const goToPage = (page: number) => {
    const next = Math.max(1, Math.min(totalPages, page));
    setCurrentPage(next);
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  if (isLoading) {
    return (
      <AppShell>
        <div className="flex items-center justify-center min-h-[60vh]">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto"></div>
            <p className="mt-4 text-muted-foreground">Loading doctors...</p>
          </div>
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <h1 className="text-2xl">Find a doctor</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        {results.length} verified specialists available near you
      </p>

      {/* AI recommendation banner */}
      {specialtyParam && specialtyParam !== "Emergency Medicine" && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-primary/30 bg-primary/5 px-4 py-3 text-sm">
          <span className="text-primary font-medium">🤖 AI recommended:</span>
          <span className="font-semibold text-foreground">{specialtyParam}</span>
          <button
            onClick={() => setSpecialty(null)}
            className="ml-auto flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition"
          >
            <X size={14} /> Clear filter
          </button>
        </div>
      )}

      {/* Emergency banner — shown when AI flagged emergency but user landed here */}
      {specialtyParam === "Emergency Medicine" && (
        <div className="mt-4 rounded-xl border border-red-300 bg-red-50 px-4 py-4 text-sm space-y-2">
          <p className="font-semibold text-red-700 flex items-center gap-2">⚠️ Emergency symptoms detected</p>
          <p className="text-red-600 text-xs">If you are experiencing a medical emergency, please call <strong>112</strong> or go to your nearest emergency room immediately. Showing all available doctors below.</p>
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[280px_1fr]">
        <aside className="surface-card h-fit space-y-6 p-5">
          {/* Location Filter */}
          <div>
            <div className="flex items-center justify-between">
              <p className="font-display text-sm font-semibold flex items-center gap-1.5">
                <MapPin size={16} className="text-primary" /> Location
              </p>
              {(selectedLocation || searchLocation) && (
                <button
                  onClick={() => {
                    setSelectedLocation(null);
                    setSearchLocation("");
                  }}
                  className="text-xs text-primary hover:underline"
                >
                  Clear
                </button>
              )}
            </div>

            <div className="relative mt-2">
              <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <input
                type="text"
                placeholder="Search city/area..."
                value={searchLocation}
                onChange={(e) => setSearchLocation(e.target.value)}
                className="w-full rounded-md border border-border bg-surface-alt py-1.5 pl-8 pr-7 text-xs outline-none focus:border-primary focus:bg-surface"
              />
              {searchLocation && (
                <button
                  onClick={() => setSearchLocation("")}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X size={12} />
                </button>
              )}
            </div>

            {locations.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pr-1">
                <button
                  onClick={() => setSelectedLocation(null)}
                  className={`rounded-full px-2.5 py-1 text-xs transition ${!selectedLocation ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground hover:bg-surface"}`}
                >
                  All Cities
                </button>
                {locations.map((loc) => (
                  <button
                    key={loc}
                    onClick={() => setSelectedLocation(loc === selectedLocation ? null : loc)}
                    className={`rounded-full px-2.5 py-1 text-xs transition ${selectedLocation === loc ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground hover:bg-surface"}`}
                  >
                    {loc.split(",")[0]}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div>
            <p className="font-display text-sm font-semibold">Speciality</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                onClick={() => setSpecialty(null)}
                className={`rounded-full px-3 py-1 text-xs transition ${!specialty ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground"}`}
              >
                All
              </button>
              {specialties.map((s) => (
                <button
                  key={s}
                  onClick={() => setSpecialty(s)}
                  className={`rounded-full px-3 py-1 text-xs transition ${specialty?.toLowerCase() === s.toLowerCase() ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground"}`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="font-display text-sm font-semibold">
              Minimum rating <span className="data-num text-primary">{minRating.toFixed(1)}</span>
            </p>
            <input
              type="range"
              min={0}
              max={5}
              step={0.1}
              value={minRating}
              onChange={(e) => setMinRating(Number(e.target.value))}
              className="mt-3 w-full accent-[var(--color-primary)]"
            />
          </div>

          <div>
            <p className="font-display text-sm font-semibold">
              Max fee <span className="data-num text-primary">₹{maxFee}</span>
            </p>
            <input
              type="range"
              min={0}
              max={2000}
              step={50}
              value={maxFee}
              onChange={(e) => setMaxFee(Number(e.target.value))}
              className="mt-3 w-full accent-[var(--color-primary)]"
            />
          </div>
        </aside>

        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            {paginatedResults.length > 0 ? (
              paginatedResults.map((d) => (
                <article key={d.id} className="surface-card lift-on-hover flex flex-col p-5">
                  <div className="flex items-center gap-3">
                    <span className="grid size-12 place-items-center rounded-full bg-primary/10 font-display font-semibold text-primary">
                      {d.full_name
                        ?.split(" ")
                        .map((n: string) => n[0])
                        .join("") || "DR"}
                    </span>
                    <div>
                      <h2 className="text-base">{d.full_name || "Doctor"}</h2>
                      <p className="text-xs text-muted-foreground">
                        {d.specialty || "General"} · {d.years_experience ?? d.years_of_experience ?? 0} yrs
                      </p>
                    </div>
                    <span className="ml-auto inline-flex items-center gap-1 rounded-full bg-surface-alt px-2 py-1 text-xs">
                      <Star size={14} strokeWidth={1.75} className="text-accent" />
                      <span className="data-num">{d.rating || "N/A"}</span>
                    </span>
                  </div>

                  <p className="mt-3 text-sm text-muted-foreground">
                    {d.bio || "Experienced healthcare professional"}
                  </p>

                  <p className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <MapPin size={15} strokeWidth={1.75} className="text-primary shrink-0" /> 
                    <span>{d.location || d.city || "Location not specified"}</span>
                  </p>
                  <p className="mt-1 text-xs text-success">
                    {d.is_available_online || d.is_available ? "Available now" : "Schedule appointment"}
                  </p>

                  <div className="mt-4 flex items-center gap-3 border-t border-border pt-4">
                    <span className="data-num text-lg font-semibold">
                      ₹{d.consultation_fee || 0}
                    </span>
                    <button
                      onClick={() => openBookingModal(d)}
                      className="ml-auto rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition hover:bg-primary/90 active:scale-[0.98] cursor-pointer"
                    >
                      Book
                    </button>
                  </div>
                </article>
              ))
            ) : (
              <div className="col-span-2 text-center py-12">
                <p className="text-muted-foreground">No doctors found matching your criteria</p>
              </div>
            )}
          </div>

          {results.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-4 border-t border-border pt-4">
              <p className="text-xs text-muted-foreground">
                Showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, results.length)} of {results.length} doctors
              </p>

              {totalPages > 1 && (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={safePage === 1}
                    onClick={() => goToPage(safePage - 1)}
                    className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition hover:bg-surface-alt disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    <ChevronLeft size={14} /> Prev
                  </button>

                  {Array.from({ length: totalPages }, (_, idx) => idx + 1).map((page) => (
                    <button
                      key={page}
                      type="button"
                      onClick={() => goToPage(page)}
                      className={`min-w-8 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                        safePage === page
                          ? "bg-primary text-primary-foreground"
                          : "border border-border bg-surface text-muted-foreground hover:bg-surface-alt hover:text-foreground"
                      }`}
                    >
                      {page}
                    </button>
                  ))}

                  <button
                    type="button"
                    disabled={safePage === totalPages}
                    onClick={() => goToPage(safePage + 1)}
                    className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition hover:bg-surface-alt disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    Next <ChevronRight size={14} />
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Book Appointment Modal */}
      {bookingDoctor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl border border-border bg-surface p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-4 border-b border-border pb-4">
              <div>
                <h3 className="text-lg font-semibold">Book Appointment</h3>
                <p className="text-sm text-muted-foreground">
                  {bookingDoctor.full_name} · {bookingDoctor.specialty} · ₹{bookingDoctor.consultation_fee || 0}
                </p>
              </div>
              <button
                onClick={() => setBookingDoctor(null)}
                className="rounded-lg p-1.5 text-muted-foreground hover:bg-surface-alt hover:text-foreground transition"
                aria-label="Close modal"
              >
                <X size={18} />
              </button>
            </div>

            <div className="mt-5 space-y-5">
              {/* Consultation Type */}
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Consultation Type
                </label>
                <div className="mt-2 grid grid-cols-3 gap-2">
                  {[
                    { id: "video" as const, label: "Video", icon: Video },
                    { id: "audio" as const, label: "Audio", icon: Phone },
                    { id: "in-person" as const, label: "In-person", icon: Building2 },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setConsultationType(opt.id)}
                      className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium transition ${
                        consultationType === opt.id
                          ? "border-primary bg-primary/10 text-primary"
                          : "border-border bg-surface-alt text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      <opt.icon size={14} />
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Available Slots */}
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                  <Calendar size={14} /> Select Date & Time Slot
                </label>

                {loadingSlots ? (
                  <div className="py-8 text-center">
                    <div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-primary border-t-transparent" />
                    <p className="mt-2 text-xs text-muted-foreground">Loading available slots...</p>
                  </div>
                ) : slots.length === 0 ? (
                  <div className="mt-2 rounded-xl border border-border bg-surface-alt p-4 text-center text-sm text-muted-foreground">
                    No available slots found for this doctor in the next 7 days.
                  </div>
                ) : (
                  <div className="mt-2 space-y-3 max-h-56 overflow-y-auto pr-1">
                    {Object.entries(slotsByDate).map(([dateStr, daySlots]) => (
                      <div key={dateStr} className="rounded-xl border border-border bg-background p-3">
                        <p className="text-xs font-semibold text-foreground mb-2">
                          {new Date(dateStr + "T00:00:00").toLocaleDateString("en-US", {
                            weekday: "short",
                            month: "short",
                            day: "numeric",
                          })}
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {daySlots.map((slot) => (
                            <button
                              key={slot.id}
                              type="button"
                              onClick={() => setSelectedSlotId(slot.id)}
                              className={`inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                                selectedSlotId === slot.id
                                  ? "border-primary bg-primary text-primary-foreground"
                                  : "border-border bg-surface hover:border-primary/50 text-foreground"
                              }`}
                            >
                              <Clock size={12} />
                              {slot.time_slot}
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Reason */}
              <div>
                <label className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Reason for Consultation
                </label>
                <textarea
                  rows={2}
                  value={bookingReason}
                  onChange={(e) => setBookingReason(e.target.value)}
                  placeholder="Briefly describe your symptoms or reason for visit..."
                  className="mt-2 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary"
                />
              </div>
            </div>

            <div className="mt-6 flex items-center justify-end gap-3 border-t border-border pt-4">
              <button
                type="button"
                onClick={() => setBookingDoctor(null)}
                className="rounded-lg px-4 py-2 text-sm font-medium text-muted-foreground hover:bg-surface-alt"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isBooking || loadingSlots || !selectedSlotId}
                onClick={handleConfirmBooking}
                className="rounded-lg bg-primary px-5 py-2 text-sm font-medium text-primary-foreground transition hover:bg-primary/90 disabled:opacity-50"
              >
                {isBooking ? "Booking..." : "Confirm Booking"}
              </button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
