import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { adminAPI, authAPI } from "@/lib/api";
import { toast } from "sonner";
import { Users, UserPlus, Stethoscope, Mail, Phone, Activity, ChevronDown } from "lucide-react";

export const Route = createFileRoute("/admin")({
  component: AdminDashboard,
});

function AdminDashboard() {
  const navigate = useNavigate();
  const [users, setUsers] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"all" | "doctors" | "patients">("all");
  
  // Add Doctor Form state
  const [isAddingDoctor, setIsAddingDoctor] = useState(false);
  const [doctorForm, setDoctorForm] = useState({
    fullName: "",
    email: "",
    phone: "",
    password: "",
    specialization: "General Physician",
    location: "Mumbai, Maharashtra"
  });

  useEffect(() => {
    checkAdminAndLoadData();
  }, []);

  const checkAdminAndLoadData = async () => {
    try {
      const userRes = await authAPI.getCurrentUser();
      if (userRes?.user?.role !== "admin" && userRes?.role !== "admin") {
        toast.error("Unauthorized. Admin access only.");
        navigate({ to: "/" });
        return;
      }
      
      const [usersRes, dashRes] = await Promise.all([
        adminAPI.getUsers(100),
        adminAPI.getDashboard()
      ]);
      
      setUsers(usersRes.users || []);
      setStats(dashRes.dashboard || null);
    } catch (error: any) {
      console.error("Admin error:", error);
      toast.error("Failed to load admin data");
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddDoctor = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminAPI.addDoctor({
        full_name: doctorForm.fullName,
        email: doctorForm.email,
        phone: doctorForm.phone,
        password: doctorForm.password,
        specialization: doctorForm.specialization,
        location: doctorForm.location,
        clinic_address: doctorForm.location
      });
      toast.success("Doctor account created successfully!");
      setIsAddingDoctor(false);
      setDoctorForm({ fullName: "", email: "", phone: "", password: "", specialization: "General Physician", location: "Mumbai, Maharashtra" });
      
      // Reload users
      const usersRes = await adminAPI.getUsers(100);
      setUsers(usersRes.users || []);
    } catch (error: any) {
      toast.error(error.message || "Failed to create doctor");
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-5xl space-y-8 animate-fade-up">
        <header>
          <h1 className="text-2xl font-semibold">Admin Dashboard</h1>
          <p className="text-muted-foreground">Manage users and monitor platform activity</p>
        </header>

        {stats && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="surface-card p-4">
              <div className="flex items-center gap-2 text-muted-foreground">
                <Users size={18} />
                <h3 className="text-sm font-medium">Total Users</h3>
              </div>
              <p className="mt-2 text-2xl font-semibold">{stats.total_users}</p>
            </div>
            <div className="surface-card p-4">
              <div className="flex items-center gap-2 text-muted-foreground">
                <Activity size={18} />
                <h3 className="text-sm font-medium">Appointments Today</h3>
              </div>
              <p className="mt-2 text-2xl font-semibold">{stats.appointments_today}</p>
            </div>
          </div>
        )}

        <div className="flex items-center justify-between">
          <h2 className="text-xl font-semibold">User Directory</h2>
          <button 
            onClick={() => setIsAddingDoctor(!isAddingDoctor)}
            className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground transition hover:opacity-90"
          >
            <UserPlus size={18} />
            {isAddingDoctor ? "Cancel" : "Add Doctor"}
          </button>
        </div>

        {isAddingDoctor && (
          <form onSubmit={handleAddDoctor} className="surface-card p-6 space-y-4">
            <h3 className="text-lg font-medium mb-4">Create New Doctor Account</h3>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-sm font-medium">
                Full Name
                <input required type="text" value={doctorForm.fullName} onChange={e => setDoctorForm({...doctorForm, fullName: e.target.value})} className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2" />
              </label>
              <label className="block text-sm font-medium">
                Email
                <input required type="email" value={doctorForm.email} onChange={e => setDoctorForm({...doctorForm, email: e.target.value})} className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2" />
              </label>
              <label className="block text-sm font-medium">
                Phone
                <input type="tel" value={doctorForm.phone} onChange={e => setDoctorForm({...doctorForm, phone: e.target.value})} className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2" />
              </label>
              <label className="block text-sm font-medium">
                Password
                <input required minLength={6} type="password" value={doctorForm.password} onChange={e => setDoctorForm({...doctorForm, password: e.target.value})} className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2" />
              </label>
              <label className="block text-sm font-medium">
                Specialization
                <div className="relative mt-1">
                  <select 
                    required 
                    value={doctorForm.specialization} 
                    onChange={e => setDoctorForm({...doctorForm, specialization: e.target.value})} 
                    className="block w-full appearance-none rounded-md border border-border bg-surface px-3 py-2 pr-10 outline-none transition focus:border-primary focus:ring-1 focus:ring-primary/20"
                  >
                    <option value="General Physician">General Physician</option>
                    <option value="Cardiologist">Cardiologist</option>
                    <option value="Dermatologist">Dermatologist</option>
                    <option value="Neurologist">Neurologist</option>
                    <option value="Pediatrician">Pediatrician</option>
                    <option value="Orthopedist">Orthopedist</option>
                    <option value="Psychiatrist">Psychiatrist</option>
                    <option value="Gynecologist">Gynecologist</option>
                    <option value="Oncologist">Oncologist</option>
                    <option value="Ophthalmologist">Ophthalmologist</option>
                  </select>
                  <ChevronDown size={16} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
                </div>
              </label>
              <label className="block text-sm font-medium">
                Clinic Location / City
                <input 
                  type="text" 
                  placeholder="e.g. Mumbai, Maharashtra" 
                  value={doctorForm.location} 
                  onChange={e => setDoctorForm({...doctorForm, location: e.target.value})} 
                  className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2" 
                />
              </label>
            </div>
            <div className="pt-4">
              <button type="submit" className="rounded-lg bg-primary px-6 py-2 text-sm font-medium text-primary-foreground">
                Create Doctor
              </button>
            </div>
          </form>
        )}

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 rounded-lg bg-surface-alt p-1">
            <button
              onClick={() => setActiveTab("all")}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
                activeTab === "all" ? "bg-surface text-primary shadow-sm" : "text-muted-foreground"
              }`}
            >
              All Users
            </button>
            <button
              onClick={() => setActiveTab("doctors")}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
                activeTab === "doctors" ? "bg-surface text-primary shadow-sm" : "text-muted-foreground"
              }`}
            >
              Doctors
            </button>
            <button
              onClick={() => setActiveTab("patients")}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
                activeTab === "patients" ? "bg-surface text-primary shadow-sm" : "text-muted-foreground"
              }`}
            >
              Patients
            </button>
          </div>
        </div>

        <div className="surface-card overflow-hidden">
          <table className="w-full text-left text-sm">
            <thead className="bg-surface-alt">
              <tr>
                <th className="px-4 py-3 font-medium">Name</th>
                <th className="px-4 py-3 font-medium">Role</th>
                <th className="px-4 py-3 font-medium">Email</th>
                <th className="px-4 py-3 font-medium">Joined</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {users
                .filter(user => activeTab === "all" || user.role === activeTab || (activeTab === 'doctors' && user.role === 'doctor') || (activeTab === 'patients' && user.role === 'patient'))
                .map(user => (
                <tr key={user.id}>
                  <td className="px-4 py-3">{user.name}</td>
                  <td className="px-4 py-3">
                    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                      user.role === 'doctor' ? 'bg-blue-100 text-blue-700' : 
                      user.role === 'admin' ? 'bg-purple-100 text-purple-700' : 
                      'bg-green-100 text-green-700'
                    }`}>
                      {user.role}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">{user.email}</td>
                  <td className="px-4 py-3 text-muted-foreground">{new Date(user.joined_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {users.filter(user => activeTab === "all" || user.role === activeTab || (activeTab === 'doctors' && user.role === 'doctor') || (activeTab === 'patients' && user.role === 'patient')).length === 0 && !isLoading && (
            <div className="p-8 text-center text-muted-foreground">No users found</div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
