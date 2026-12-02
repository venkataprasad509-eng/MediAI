import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { HeartPulse } from "lucide-react";
import authPanel from "@/assets/auth-panel.jpg";
import { authAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/login")({
  head: () => ({
    meta: [
      { title: "Log in — MediConnect" },
      {
        name: "description",
        content: "Sign in to MediConnect to reach your doctors, prescriptions and care records.",
      },
      { property: "og:title", content: "Log in — MediConnect" },
      { property: "og:description", content: "Access your MediConnect patient or doctor account." },
    ],
  }),
  component: LoginPage,
});

function LoginPage() {
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setIsLoading(true);

    const formData = new FormData(e.currentTarget);
    const email = formData.get("email") as string;
    const password = formData.get("password") as string;

    try {
      const response = await authAPI.login(email, password);
      
      if (response.access_token) {
        localStorage.setItem("token", response.access_token);
        localStorage.setItem("user", JSON.stringify(response.user));
        toast.success("Login successful!");
        
        // Handle redirect
        const urlParams = new URLSearchParams(window.location.search);
        let redirectTo = urlParams.get("redirect");
        
        if (!redirectTo) {
          if (response.user.role === "admin") {
            redirectTo = "/admin";
          } else if (response.user.role === "doctor") {
            redirectTo = "/doctor-dashboard";
          } else {
            redirectTo = "/dashboard";
          }
        }
        
        navigate({ to: redirectTo as any });
      }
    } catch (error: any) {
      console.error("Login error:", error);
      toast.error(error.message || "Login failed. Please check your credentials.");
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
          <h1 className="text-3xl">Welcome back</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Sign in to continue your care where you left off.
          </p>

          <form
            className="mt-6 space-y-4"
            onSubmit={handleLogin}
          >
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
              Password
              <input
                type="password"
                name="password"
                required
                placeholder="••••••••"
                className="mt-1.5 h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none transition focus:border-primary"
              />
            </label>
            <button
              type="submit"
              disabled={isLoading}
              className="h-11 w-full rounded-lg bg-primary text-sm font-medium text-primary-foreground transition active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLoading ? "Logging in..." : "Log in"}
            </button>
          </form>

          <div className="my-5 flex items-center gap-3 text-xs text-muted-foreground">
            <span className="h-px flex-1 bg-border" /> or <span className="h-px flex-1 bg-border" />
          </div>

          <button className="h-11 w-full rounded-lg border border-border bg-surface text-sm font-medium transition hover:bg-surface-alt active:scale-[0.98]">
            Continue with Google
          </button>

          <p className="mt-6 text-sm text-muted-foreground">
            New here?{" "}
            <Link to="/register" className="font-medium text-primary">
              Create an account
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
