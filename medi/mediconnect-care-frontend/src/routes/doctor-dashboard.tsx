import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { AppShell } from "@/components/app-shell";
import { useEffect, useMemo, useState } from "react";
import { authAPI, appointmentsAPI, consultAPI, doctorsAPI } from "@/lib/api";
import { toast } from "sonner";
import { CalendarCheck, Video, FileText, Clock, Link2, PenSquare, Plus, CheckCircle2, Calendar } from "lucide-react";

export const Route = createFileRoute("/doctor-dashboard")({
  component: DoctorDashboard,
});

function DoctorDashboard() {
  const navigate = useNavigate();
  const [user, setUser] = useState<any>(null);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [slots, setSlots] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Add slot state
  const [newSlotDate, setNewSlotDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [newSlotTime, setNewSlotTime] = useState("10:30");
  const [addingSlot, setAddingSlot] = useState(false);

  // Modal states
  const [editingMeeting, setEditingMeeting] = useState<any>(null);
  const [timeSlot, setTimeSlot] = useState("");
  const [meetingUrl, setMeetingUrl] = useState("");

  const [issuingPrescription, setIssuingPrescription] = useState<any>(null);
  const [diagnosis, setDiagnosis] = useState("");
  const [medications, setMedications] = useState("");
  const [instructions, setInstructions] = useState("");

  useEffect(() => {
    loadDashboard();
  }, []);

  const loadDashboard = async () => {
    try {
      setLoading(true);
      const userRes = await authAPI.getCurrentUser();
      const currentUser = userRes?.user || userRes;
      setUser(currentUser);
      
      if (currentUser?.role !== 'doctor') {
        toast.error("Access denied. Doctor account required.");
        navigate({ to: "/" });
        return;
      }

      const [res, mySlots] = await Promise.all([
        appointmentsAPI.myAppointments(),
        doctorsAPI.getMySlots(currentUser.id).catch(() => []),
      ]);
      setAppointments(res.appointments || []);
      setSlots(Array.isArray(mySlots) ? mySlots : []);
    } catch (err: any) {
      toast.error(err.message || "Failed to load dashboard");
      if (err.message?.includes("401")) {
        navigate({ to: "/login" });
      }
    } finally {
      setLoading(false);
    }
  };

  const handleAddSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user?.id || !newSlotDate || !newSlotTime) return;
    setAddingSlot(true);
    try {
      await doctorsAPI.addSlot(user.id, {
        available_date: newSlotDate,
        time_slot: newSlotTime.slice(0, 5),
        max_appointments: 1,
      });
      toast.success("Availability slot added");
      const updated = await doctorsAPI.getMySlots(user.id);
      setSlots(Array.isArray(updated) ? updated : []);
    } catch (err: any) {
      toast.error(err.message || "Failed to add slot");
    } finally {
      setAddingSlot(false);
    }
  };

  const handleToggleSlot = async (slot: any) => {
    if (!user?.id) return;
    try {
      const nextState = !slot.is_available;
      await doctorsAPI.updateAvailability(user.id, [{ id: slot.id, is_available: nextState }]);
      setSlots((prev) => prev.map((s) => (s.id === slot.id ? { ...s, is_available: nextState } : s)));
      toast.success(nextState ? "Slot marked available" : "Slot blocked");
    } catch (err: any) {
      toast.error(err.message || "Failed to update slot");
    }
  };

  const handleCompleteAppointment = async (aptId: string) => {
    try {
      await appointmentsAPI.complete(aptId, { consultation_notes: "Consultation completed" });
      toast.success("Appointment marked as completed");
      loadDashboard();
    } catch (err: any) {
      toast.error(err.message || "Failed to complete appointment");
    }
  };

  const slotsByDate = useMemo(() => {
    const groups: Record<string, any[]> = {};
    for (const s of slots) {
      const key = String(s.available_date || "");
      if (!key) continue;
      const arr = groups[key] ?? (groups[key] = []);
      arr.push(s);
    }
    return groups;
  }, [slots]);

  const handleUpdateMeeting = async () => {
    try {
      await appointmentsAPI.updateMeeting(editingMeeting.id, {
        time_slot: timeSlot,
        meeting_url: meetingUrl
      });
      toast.success("Meeting details updated");
      setEditingMeeting(null);
      loadDashboard();
    } catch (err: any) {
      toast.error(err.message || "Failed to update meeting");
    }
  };

  const handleIssuePrescription = async () => {
    try {
      // Parse medications roughly from newline separated string
      const medList = medications.split("\n").filter(m => m.trim() !== "").map(m => ({ name: m.trim() }));
      
      await consultAPI.createPrescription(issuingPrescription.id, {
        diagnosis,
        medications: medList,
        instructions,
        notes: ""
      });
      toast.success("Prescription issued successfully");
      setIssuingPrescription(null);
      setDiagnosis("");
      setMedications("");
      setInstructions("");
    } catch (err: any) {
      toast.error(err.message || "Failed to issue prescription");
    }
  };

  return (
    <AppShell>
      <div className="space-y-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">
            Welcome back, {user?.full_name || "Doctor"}
          </h1>
          <p className="text-muted-foreground mt-2">
            Manage your upcoming consultations and patient records.{user?.email ? ` (${user.email})` : ""}
          </p>
        </div>

        {loading ? (
          <div className="flex justify-center py-12"><div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" /></div>
        ) : (
          <div className="grid gap-6">
            <h2 className="text-xl font-semibold">Upcoming Appointments ({appointments.length})</h2>
            
            {appointments.length === 0 ? (
              <div className="rounded-xl border border-border bg-surface p-8 text-center">
                <p className="text-muted-foreground">You have no upcoming appointments.</p>
              </div>
            ) : (
              appointments.map(apt => (
                <div key={apt.id} className="rounded-xl border border-border bg-surface p-6 shadow-sm flex flex-col md:flex-row justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-lg">{apt.patient_name || "Patient"}</span>
                      <span className="rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary">
                        {apt.consultation_type}
                      </span>
                    </div>
                    <div className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-4 text-sm text-muted-foreground">
                      <span className="flex items-center gap-1.5"><CalendarCheck size={16} /> {new Date(apt.appointment_date).toLocaleDateString()}</span>
                      <span className="flex items-center gap-1.5"><Clock size={16} /> {apt.time_slot}</span>
                    </div>
                    {apt.reason && <p className="text-sm mt-2"><span className="font-medium">Reason:</span> {apt.reason}</p>}
                    
                    {apt.meeting_url ? (
                      <div className="flex items-center gap-2 mt-3 p-3 rounded-lg bg-green-500/10 text-green-600 border border-green-500/20 text-sm font-medium">
                        <Video size={16} />
                        Meeting link active
                        <a href={apt.meeting_url} target="_blank" rel="noreferrer" className="ml-auto underline underline-offset-4 hover:text-green-700">Join</a>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 mt-3 p-3 rounded-lg bg-amber-500/10 text-amber-600 border border-amber-500/20 text-sm font-medium">
                        <Link2 size={16} />
                        No meeting link provided yet
                      </div>
                    )}
                  </div>
                  
                  <div className="flex flex-row flex-wrap md:flex-col gap-2 shrink-0">
                    <button 
                      onClick={() => {
                        setEditingMeeting(apt);
                        setTimeSlot(apt.time_slot || "");
                        setMeetingUrl(apt.meeting_url || "");
                      }}
                      className="flex-1 flex items-center justify-center gap-2 rounded-lg bg-surface-alt px-4 py-2 text-sm font-medium border border-border hover:bg-border transition"
                    >
                      <PenSquare size={16} /> Edit Meeting
                    </button>
                    <button 
                      onClick={() => setIssuingPrescription(apt)}
                      className="flex-1 flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 transition"
                    >
                      <FileText size={16} /> Write Prescription
                    </button>
                    <button
                      onClick={() => handleCompleteAppointment(apt.id)}
                      className="flex-1 flex items-center justify-center gap-2 rounded-lg border border-border bg-surface px-4 py-2 text-sm font-medium text-foreground hover:bg-surface-alt transition"
                    >
                      <CheckCircle2 size={16} /> Mark Complete
                    </button>
                  </div>
                </div>
              ))
            )}

            {/* Doctor Availability Slots Section */}
            <div className="mt-6 rounded-xl border border-border bg-surface p-6 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-xl font-semibold flex items-center gap-2">
                    <Calendar size={20} className="text-primary" /> My Availability Slots
                  </h2>
                  <p className="text-xs text-muted-foreground mt-1">
                    Patients can book any green slot below. Click a slot to toggle availability or add a new time.
                  </p>
                </div>

                <form onSubmit={handleAddSlot} className="flex flex-wrap items-center gap-2">
                  <input
                    type="date"
                    value={newSlotDate}
                    min={new Date().toISOString().split("T")[0]}
                    onChange={(e) => setNewSlotDate(e.target.value)}
                    className="rounded-lg border border-border bg-background px-3 py-1.5 text-sm"
                    required
                  />
                  <input
                    type="time"
                    value={newSlotTime}
                    onChange={(e) => setNewSlotTime(e.target.value)}
                    className="rounded-lg border border-border bg-background px-3 py-1.5 text-sm"
                    required
                  />
                  <button
                    type="submit"
                    disabled={addingSlot}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
                  >
                    <Plus size={16} /> {addingSlot ? "Adding..." : "Add Slot"}
                  </button>
                </form>
              </div>

              {slots.length === 0 ? (
                <p className="text-sm text-muted-foreground">No upcoming slots configured yet. Add one above.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {Object.entries(slotsByDate).map(([dateStr, daySlots]) => (
                    <div key={dateStr} className="rounded-xl border border-border bg-background p-3">
                      <p className="text-xs font-semibold text-foreground mb-2">
                        {new Date(dateStr + "T00:00:00").toLocaleDateString("en-US", {
                          weekday: "short",
                          month: "short",
                          day: "numeric",
                        })}
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {daySlots.map((slot) => {
                          const isBooked = (slot.current_appointments || 0) >= (slot.max_appointments || 1);
                          return (
                            <button
                              key={slot.id}
                              type="button"
                              onClick={() => handleToggleSlot(slot)}
                              title={isBooked ? "Slot booked" : slot.is_available ? "Click to block slot" : "Click to enable slot"}
                              className={`rounded-md px-2.5 py-1 text-xs font-medium border transition ${
                                isBooked
                                  ? "border-amber-500/30 bg-amber-500/10 text-amber-700"
                                  : slot.is_available
                                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20"
                                  : "border-border bg-surface-alt text-muted-foreground line-through"
                              }`}
                            >
                              {slot.time_slot} {isBooked ? "(Booked)" : ""}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Edit Meeting Modal */}
      {editingMeeting && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-border bg-surface p-6 shadow-xl">
            <h3 className="text-xl font-bold mb-4">Update Meeting Details</h3>
            <div className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">Time Slot</label>
                <input value={timeSlot} onChange={e => setTimeSlot(e.target.value)} className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm" placeholder="e.g. 10:00 AM - 10:30 AM" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Google Meet URL</label>
                <input value={meetingUrl} onChange={e => setMeetingUrl(e.target.value)} className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm" placeholder="https://meet.google.com/..." />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button onClick={() => setEditingMeeting(null)} className="rounded-lg px-4 py-2 text-sm font-medium hover:bg-surface-alt">Cancel</button>
              <button onClick={handleUpdateMeeting} className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90">Save Details</button>
            </div>
          </div>
        </div>
      )}

      {/* Issue Prescription Modal */}
      {issuingPrescription && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl border border-border bg-surface p-6 shadow-xl">
            <h3 className="text-xl font-bold mb-4">Issue Prescription</h3>
            <div className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">Diagnosis</label>
                <input value={diagnosis} onChange={e => setDiagnosis(e.target.value)} className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm" placeholder="e.g. Viral Pharyngitis" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Medications (One per line)</label>
                <textarea rows={3} value={medications} onChange={e => setMedications(e.target.value)} className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm" placeholder="Paracetamol 500mg&#10;Amoxicillin 250mg" />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">General Instructions</label>
                <textarea rows={3} value={instructions} onChange={e => setInstructions(e.target.value)} className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm" placeholder="Rest for 3 days, drink plenty of fluids." />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button onClick={() => setIssuingPrescription(null)} className="rounded-lg px-4 py-2 text-sm font-medium hover:bg-surface-alt">Cancel</button>
              <button onClick={handleIssuePrescription} className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90">Submit Prescription</button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
