import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { HeartPulse, Stethoscope, User } from "lucide-react";
import authPanel from "@/assets/auth-panel.jpg";
import { authAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/register")({
  head: () => ({
    meta: [
      { title: "Sign Up — MediConnect" },
      {
        name: "description",
        content: "Create your MediConnect account to access healthcare services.",
      },
      { property: "og:title", content: "Sign Up — MediConnect" },
      { property: "og:description", content: "Join MediConnect for better healthcare access." },
    ],
  }),
  component: RegisterPage,
});

function RegisterPage() {
  const [role, setRole] = useState<"patient" | "doctor">("patient");
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  const handleRegister = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsLoading(true);

    const formData = new FormData(e.currentTarget);
    const email = formData.get("email") as string;
    const password = formData.get("password") as string;
    const fullName = formData.get("fullName") as string;
    const phone = formData.get("phone") as string;

    try {
      await authAPI.register({
        email,
        password,
        full_name: fullName,
        role,
        phone,
      });

      toast.success("Account created! Please log in.");
      navigate({ to: "/login" });
    } catch (error: any) {
      console.error("Registration error:", error);
      toast.error(error.message || "Registration failed. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col justify-center px-6 py-12 sm:px-16">
        <Link to="/" className="mb-10 flex items-center gap-2">
          <span className="grid size-9 place-items-center rounded-lg bg-primary text-primary-foreground">
            <HeartPulse size={20} strokeWidth={1.75} />
          </span>
          <span className="font-display text-lg font-semibold">MediConnect</span>
        </Link>

        <div className="w-full max-w-sm animate-fade-up">
          <h1 className="text-3xl">Create your account</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Join MediConnect to access quality healthcare services.
          </p>

          <form className="mt-6 space-y-4" onSubmit={handleRegister}>
            <label className="block text-sm font-medium">
              Full Name
              <input
                type="text"
                name="fullName"
                required
                placeholder="John Doe"
                className="mt-1.5 h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none transition focus:border-primary"
              />
            </label>
            <label className="block text-sm font-medium">
              Email
              <input
                type="email"
                name="email"
                required
                placeholder="you@example.com"
                className="mt-1.5 h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none transition focus:border-primary"
              />
            </label>
            <label className="block text-sm font-medium">
              Phone
              <input
                type="tel"
                name="phone"
                required
                placeholder="+1 (555) 000-0000"
                className="mt-1.5 h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none transition focus:border-primary"
              />
            </label>
            <label className="block text-sm font-medium">
              Password
              <input
                type="password"
                name="password"
                required
                minLength={8}
                placeholder="••••••••"
                className="mt-1.5 h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none transition focus:border-primary"
              />
            </label>
            <button
              type="submit"
              disabled={isLoading}
              className="h-11 w-full rounded-lg bg-primary text-sm font-medium text-primary-foreground transition active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLoading ? "Creating account..." : `Sign up as ${role}`}
            </button>
          </form>

          <div className="my-5 flex items-center gap-3 text-xs text-muted-foreground">
            <span className="h-px flex-1 bg-border" /> or <span className="h-px flex-1 bg-border" />
          </div>

          <button className="h-11 w-full rounded-lg border border-border bg-surface text-sm font-medium transition hover:bg-surface-alt active:scale-[0.98]">
            Continue with Google
          </button>

          <p className="mt-6 text-sm text-muted-foreground">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-primary">
              Log in
            </Link>
          </p>
        </div>
      </div>

      <div className="relative hidden lg:block">
        <img
          src={authPanel}
          alt=""
          loading="lazy"
          width={1024}
          height={1280}
          className="size-full object-cover"
        />
      </div>
    </div>
  );
}
