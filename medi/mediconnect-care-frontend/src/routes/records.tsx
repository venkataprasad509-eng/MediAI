import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Download, FileText, FlaskConical, NotebookPen, Upload, Video, CalendarCheck, Package } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { recordsAPI, appointmentsAPI, pharmacyAPI, authAPI, consultAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/records")({
  head: () => ({
    meta: [
      { title: "Medical records — MediConnect" },
    ],
  }),
  component: Records,
});

const icons = { prescription: FileText, lab_report: FlaskConical, note: NotebookPen } as const;

function Records() {
  const [activeTab, setActiveTab] = useState<"records" | "consultations" | "orders">("records");
  
  // Records state
  const [entries, setEntries] = useState<any[]>([]);
  const [recordsFilter, setRecordsFilter] = useState<string>("all");
  
  // Appointments state
  const [appointments, setAppointments] = useState<any[]>([]);
  
  // Orders state
  const [orders, setOrders] = useState<any[]>([]);

  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setIsLoading(true);
      const userRes = await authAPI.getCurrentUser();
      const userId = userRes?.user?.id || userRes?.id;
      
      const [recordsRes, prescriptionsRes, aptRes, ordersRes] = await Promise.all([
        userId ? recordsAPI.list(userId).catch(() => ({ records: [] })) : Promise.resolve({ records: [] }),
        userId ? consultAPI.getPatientPrescriptions(userId).catch(() => ({ prescriptions: [] })) : Promise.resolve({ prescriptions: [] }),
        appointmentsAPI.myAppointments().catch(() => ({ appointments: [] })),
        pharmacyAPI.myOrders().catch(() => [])
      ]);
      
      const medicalRecords = Array.isArray(recordsRes) ? recordsRes : (recordsRes?.records || []);
      const prescriptions = Array.isArray(prescriptionsRes) ? prescriptionsRes : (prescriptionsRes?.prescriptions || []);
      
      const formattedPrescriptions = prescriptions.map((p: any) => ({
        ...p,
        record_type: 'prescription',
        title: p.diagnosis ? `Prescription for ${p.diagnosis}` : 'Prescription',
        date: p.created_at,
      }));
      
      setEntries([...medicalRecords, ...formattedPrescriptions]);
      setAppointments(aptRes.appointments || []);
      setOrders(Array.isArray(ordersRes) ? ordersRes : (ordersRes?.orders || []));
    } catch (error: any) {
      console.error("Failed to load portal data:", error);
      toast.error("Failed to load some portal data");
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownload = (record: any) => {
    let content = "";
    if (record.record_type === "prescription") {
      content = `PRESCRIPTION\nDate: ${new Date(record.created_at || record.date).toLocaleDateString()}\n`;
      content += `Diagnosis: ${record.diagnosis || 'N/A'}\n\n`;
      if (record.medications && record.medications.length > 0) {
        content += "MEDICATIONS:\n";
        record.medications.forEach((m: any, i: number) => {
          content += `${i + 1}. ${m.name || m.medication_name}\n   Dosage: ${m.dosage || 'N/A'}\n   Duration: ${m.duration || 'N/A'}\n`;
        });
      }
      content += `\nInstructions: ${record.instructions || 'None'}\n`;
      if (record.notes) content += `Notes: ${record.notes}\n`;
    } else {
      content = `RECORD: ${record.title || record.record_type || 'Medical Record'}\nDate: ${new Date(record.created_at || record.date).toLocaleDateString()}\n\n`;
      content += `Summary: ${record.summary || 'No details available.'}\n`;
    }

    const blob = new Blob([content], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(record.title || record.record_type || 'record').replace(/ /g, '_')}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const filteredRecords = entries.filter((e) => recordsFilter === "all" || e.record_type === recordsFilter);

  return (
    <AppShell>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Patient Portal</h1>
      </div>

      <div className="mt-6 flex border-b border-border">
        <button
          onClick={() => setActiveTab("records")}
          className={`pb-3 px-4 text-sm font-medium transition ${activeTab === "records" ? "border-b-2 border-primary text-primary" : "text-muted-foreground hover:text-foreground"}`}
        >
          Medical Records
        </button>
        <button
          onClick={() => setActiveTab("consultations")}
          className={`pb-3 px-4 text-sm font-medium transition ${activeTab === "consultations" ? "border-b-2 border-primary text-primary" : "text-muted-foreground hover:text-foreground"}`}
        >
          Consultations
        </button>
        <button
          onClick={() => setActiveTab("orders")}
          className={`pb-3 px-4 text-sm font-medium transition ${activeTab === "orders" ? "border-b-2 border-primary text-primary" : "text-muted-foreground hover:text-foreground"}`}
        >
          Pharmacy Orders
        </button>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center min-h-[40vh]">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto"></div>
        </div>
      ) : (
        <div className="mt-6">
          {/* MEDICAL RECORDS TAB */}
          {activeTab === "records" && (
            <div>
              <div className="flex flex-wrap gap-2 mb-6">
                {[
                  ["all", "All"],
                  ["prescription", "Prescriptions"],
                  ["lab_report", "Lab reports"],
                  ["note", "Notes"],
                ].map(([value, label]) => (
                  <button
                    key={value}
                    onClick={() => setRecordsFilter(value as string)}
                    className={`rounded-full px-3 py-1.5 text-xs transition ${recordsFilter === value ? "bg-primary text-primary-foreground" : "bg-surface-alt text-muted-foreground"}`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <ol className="space-y-4 border-l border-border pl-6">
                {filteredRecords.length > 0 ? (
                  filteredRecords.map((e) => {
                    const Icon = icons[e.record_type as keyof typeof icons] || FileText;
                    return (
                      <li key={e.id} className="relative">
                        <span className="absolute -left-[34px] top-4 grid size-7 place-items-center rounded-full bg-primary/10 text-primary">
                          <Icon size={16} strokeWidth={1.75} />
                        </span>
                        <article className="surface-card flex items-center gap-4 p-4">
                          <div>
                            <p className="font-display text-sm font-semibold">
                              {e.title || e.record_type || "Medical Record"}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {e.doctor_name || "Healthcare Provider"} ·{" "}
                              <span className="data-num">
                                {new Date(e.created_at || e.date).toLocaleDateString()}
                              </span>
                            </p>
                          </div>
                          <button 
                            onClick={() => handleDownload(e)}
                            className="ml-auto grid size-9 place-items-center rounded-lg border border-border transition hover:bg-surface-alt"
                            title="Download as text file"
                          >
                            <Download size={18} strokeWidth={1.75} />
                          </button>
                        </article>
                      </li>
                    );
                  })
                ) : (
                  <div className="text-center py-12">
                    <p className="text-muted-foreground">No records found</p>
                  </div>
                )}
              </ol>
            </div>
          )}

          {/* CONSULTATIONS TAB */}
          {activeTab === "consultations" && (
            <div className="grid gap-4">
              {appointments.length > 0 ? (
                appointments.map((apt) => (
                  <div key={apt.id} className="rounded-xl border border-border bg-surface p-6 shadow-sm flex flex-col md:flex-row justify-between gap-4">
                    <div className="space-y-2">
                      <h3 className="font-semibold text-lg">{apt.doctor_name || "Doctor"}</h3>
                      <p className="text-sm text-muted-foreground">{apt.doctor_specialty}</p>
                      <div className="flex flex-col sm:flex-row gap-2 sm:gap-4 text-sm mt-2">
                        <span className="flex items-center gap-1.5 font-medium"><CalendarCheck size={16} /> {new Date(apt.appointment_date).toLocaleDateString()}</span>
                        <span className="flex items-center gap-1.5 font-medium text-primary bg-primary/10 px-2 rounded-md">{apt.time_slot}</span>
                      </div>
                    </div>
                    <div className="flex flex-col justify-center items-end gap-3">
                      {apt.meeting_url ? (
                        <a 
                          href={apt.meeting_url} 
                          target="_blank" 
                          rel="noreferrer"
                          className="flex items-center justify-center gap-2 rounded-lg bg-green-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-green-700 transition w-full md:w-auto shadow-sm"
                        >
                          <Video size={18} /> Join Google Meet
                        </a>
                      ) : (
                        <div className="px-4 py-2 text-sm text-amber-600 bg-amber-50 rounded-lg border border-amber-200">
                          Meeting link pending
                        </div>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <div className="text-center py-12 border border-dashed border-border rounded-xl">
                  <p className="text-muted-foreground">No upcoming consultations found.</p>
                </div>
              )}
            </div>
          )}

          {/* ORDERS TAB */}
          {activeTab === "orders" && (
            <div className="grid gap-4">
              {orders.length > 0 ? (
                orders.map((order) => (
                  <div key={order.id} className="rounded-xl border border-border bg-surface p-5 shadow-sm">
                    <div className="flex flex-wrap items-center justify-between mb-4 pb-4 border-b border-border/50 gap-4">
                      <div>
                        <p className="text-sm font-medium text-muted-foreground">Order ID</p>
                        <p className="font-mono text-xs">{order.id.split('-')[0]}</p>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-muted-foreground">Date</p>
                        <p className="text-sm font-medium">{new Date(order.created_at).toLocaleDateString()}</p>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-muted-foreground">Status</p>
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize
                          ${order.status === 'delivered' ? 'bg-green-100 text-green-800' : 
                            order.status === 'cancelled' ? 'bg-red-100 text-red-800' : 
                            'bg-blue-100 text-blue-800'}`}>
                          {order.status}
                        </span>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-muted-foreground">Total</p>
                        <p className="text-sm font-bold">₹{order.total_amount}</p>
                      </div>
                    </div>
                    <div className="flex items-start gap-3">
                      <div className="mt-1 p-2 bg-surface-alt rounded-lg">
                        <Package size={18} className="text-muted-foreground" />
                      </div>
                      <div className="text-sm text-muted-foreground">
                        <p className="font-medium text-foreground">Delivery Address</p>
                        <p>{order.delivery_address}</p>
                        {order.delivery_phone && <p>Phone: {order.delivery_phone}</p>}
                      </div>
                    </div>
                    {(() => {
                      try {
                        if (!order.notes) return null;
                        const parsed = JSON.parse(order.notes);
                        if (parsed && parsed.items && Array.isArray(parsed.items)) {
                          return (
                            <div className="mt-4 pt-4 border-t border-border/50">
                              <p className="text-sm font-medium text-foreground mb-2">Order Items</p>
                              <div className="space-y-2">
                                {parsed.items.map((item: any, idx: number) => (
                                  <div key={idx} className="flex justify-between items-center text-sm">
                                    <span className="text-muted-foreground">{item.name} x {item.quantity}</span>
                                    <span className="font-medium">₹{item.total}</span>
                                  </div>
                                ))}
                              </div>
                              {parsed.user_notes && (
                                <p className="mt-3 text-xs text-muted-foreground"><span className="font-medium">Notes:</span> {parsed.user_notes}</p>
                              )}
                            </div>
                          );
                        }
                      } catch (e) {
                        // Not JSON, just normal notes
                        return order.notes ? (
                          <div className="mt-4 pt-4 border-t border-border/50">
                            <p className="text-xs text-muted-foreground"><span className="font-medium">Notes:</span> {order.notes}</p>
                          </div>
                        ) : null;
                      }
                      return null;
                    })()}
                  </div>
                ))
              ) : (
                <div className="text-center py-12 border border-dashed border-border rounded-xl">
                  <p className="text-muted-foreground">No pharmacy orders found.</p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
