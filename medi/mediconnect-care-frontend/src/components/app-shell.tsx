import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { authAPI } from "@/lib/api";
import {
  Bell,
  HeartPulse,
  Search,
  Stethoscope,
  Pill,
  CalendarCheck,
  FileText,
  Ambulance,
  Users,
  LogOut,
  User as UserIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

interface CurrentUserData {
  id?: string;
  email?: string;
  full_name?: string;
  role?: string;
}

function getInitials(user?: CurrentUserData | null): string {
  if (!user) return "--";

  const name = user.full_name?.trim();
  if (name) {
    // If the name starts with "Dr." or "Dr ", ignore it for initials (e.g., "Dr. Rajesh Kumar" -> "RK")
    const cleanName = name.replace(/^dr\.?\s+/i, "").trim();
    const parts = cleanName.split(/\s+/).filter(Boolean);
    const first = parts[0];
    const last = parts[parts.length - 1];
    if (parts.length >= 2 && first && last) {
      return ((first[0] ?? "") + (last[0] ?? "")).toUpperCase();
    }
    if (parts.length === 1 && first && first.length > 0) {
      return first.slice(0, 2).toUpperCase();
    }
  }

  const email = user.email?.trim();
  if (email) {
    const prefix = email.split("@")[0] ?? "";
    if (prefix) return prefix.slice(0, 2).toUpperCase();
  }

  return "--";
}

const nav = [
  { to: "/dashboard", label: "Dashboard", icon: HeartPulse },
  { to: "/doctors", label: "Doctors", icon: Stethoscope },
  { to: "/symptom-check", label: "Symptom check", icon: CalendarCheck },
  { to: "/pharmacy", label: "Pharmacy", icon: Pill },
  { to: "/records", label: "Records", icon: FileText },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const navigate = useNavigate();

  // Initialize as null so SSR and initial client hydration render identically
  const [user, setUser] = useState<CurrentUserData | null>(null);
  const [userRole, setUserRole] = useState<string | null>(null);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("user");
      if (saved) {
        const parsed = JSON.parse(saved);
        setUser(parsed);
        if (parsed?.role) setUserRole(parsed.role);
      }
    } catch {}

    authAPI.getCurrentUser()
      .then((res: any) => {
        const u = res?.user || res;
        if (u && (u.email || u.role || u.full_name)) {
          setUser(u);
          if (u.role) setUserRole(u.role);
          try {
            localStorage.setItem("user", JSON.stringify(u));
          } catch {}
        }
      })
      .catch(() => {});
  }, []);

  const handleLogout = () => {
    authAPI.logout();
    localStorage.removeItem("user");
    localStorage.removeItem("token");
    setUser(null);
    setUserRole(null);
    navigate({ to: "/login" as any });
  };

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-40 border-b border-border bg-surface/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4">
          <Link to="/" className="flex items-center gap-2">
            <span className="grid size-9 place-items-center rounded-lg bg-primary text-primary-foreground">
              <HeartPulse size={20} strokeWidth={1.75} />
            </span>
            <span className="font-display text-lg font-semibold">MediConnect</span>
          </Link>

          <div className="relative mx-auto hidden w-full max-w-sm md:block">
            <Search
              size={18}
              strokeWidth={1.75}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
            />
            <input
              placeholder="Search doctors, specialities, medicines"
              className="h-10 w-full rounded-lg border border-border bg-surface-alt pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:bg-surface"
            />
          </div>

          <div className="ml-auto flex items-center gap-2">
            <Link
              to="/emergency"
              className="hidden items-center gap-2 rounded-lg bg-emergency px-3 py-2 text-sm font-medium text-emergency-foreground transition active:scale-[0.98] sm:inline-flex"
            >
              <Ambulance size={18} strokeWidth={1.75} /> SOS
            </Link>
            <button className="relative grid size-10 place-items-center rounded-lg border border-border bg-surface transition hover:bg-surface-alt">
              <Bell size={20} strokeWidth={1.75} />
              <span className="absolute right-2 top-2 size-2 rounded-full bg-primary" />
            </button>
            {user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <button
                    aria-label="User profile menu"
                    className="grid size-10 place-items-center rounded-full bg-primary/10 font-display text-sm font-semibold text-primary transition hover:bg-primary/20 focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 cursor-pointer"
                  >
                    {getInitials(user)}
                  </button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-56">
                  <DropdownMenuLabel className="font-normal">
                    <div className="flex flex-col space-y-1">
                      <p className="text-sm font-semibold leading-none text-foreground">
                        {user.full_name || "User"}
                      </p>
                      {user.email && (
                        <p className="text-xs leading-none text-muted-foreground truncate">
                          {user.email}
                        </p>
                      )}
                      {user.role && (
                        <span className="inline-block mt-1 w-fit rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium capitalize text-primary">
                          {user.role}
                        </span>
                      )}
                    </div>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    onClick={handleLogout}
                    className="cursor-pointer text-destructive focus:bg-destructive/10 focus:text-destructive"
                  >
                    <LogOut className="mr-2 size-4" />
                    <span>Log out</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <Link
                to="/login"
                className="grid size-10 place-items-center rounded-full bg-surface-alt text-muted-foreground transition hover:text-foreground"
                title="Log in"
              >
                <UserIcon size={18} />
              </Link>
            )}
          </div>
        </div>

        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-2 pb-2">
          {userRole !== 'doctor' && userRole !== 'admin' && nav.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              activeProps={{ className: "bg-primary/10 text-primary" }}
              className="flex shrink-0 items-center gap-2 rounded-full px-3 py-1.5 text-sm text-muted-foreground transition hover:bg-surface-alt"
            >
              <item.icon size={18} strokeWidth={1.75} />
              {item.label}
            </Link>
          ))}
          {userRole === 'doctor' && (
            <Link
              to="/doctor-dashboard"
              activeProps={{ className: "bg-primary/10 text-primary" }}
              className="flex shrink-0 items-center gap-2 rounded-full px-3 py-1.5 text-sm text-muted-foreground transition hover:bg-surface-alt"
            >
              <Stethoscope size={18} strokeWidth={1.75} />
              Doctor Dashboard
            </Link>
          )}
          {userRole === 'admin' && (
            <Link
              to="/admin"
              activeProps={{ className: "bg-primary/10 text-primary" }}
              className="flex shrink-0 items-center gap-2 rounded-full px-3 py-1.5 text-sm text-muted-foreground transition hover:bg-surface-alt"
            >
              <Users size={18} strokeWidth={1.75} />
              Admin Dashboard
            </Link>
          )}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl animate-fade-up px-4 py-8">{children}</main>
    </div>
  );
}
