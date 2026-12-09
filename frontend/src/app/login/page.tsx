"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import { LogoMark } from "@/components/brand/Logo";
import { Button } from "@/components/ui/Button";
import { Field, TextInput } from "@/components/ui/Field";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`/api/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        setError(
          res.status >= 500
            ? "Server unavailable. Please try again later."
            : typeof body?.detail === "string"
              ? body.detail
              : "Check your email and use a password of at least 8 characters.",
        );
        return;
      }
      router.replace("/");
      router.refresh();
    } catch {
      setError("Cannot reach the server. Is the backend running?");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen flex-col justify-between bg-surface px-6 py-12">
      <div className="flex flex-1 items-center justify-center">
        <div className="flex w-full max-w-[420px] flex-col gap-8">
          <div className="flex flex-col items-center gap-4 text-center">
            <LogoMark size={44} />
            <div className="flex flex-col gap-2">
              <h1 className="font-display text-display-lg text-on-surface">
                {mode === "login" ? "Sign in" : "Create account"}
              </h1>
              <p className="font-body text-body-md text-on-surface-variant">
                {mode === "login"
                  ? "Continue to your PlanWise AI workspace and simulated portfolio."
                  : "Start with a $1,000 simulated wallet. No real money or bank link required."}
              </p>
            </div>
          </div>

          <form onSubmit={submit} className="flex flex-col gap-5">
            <Field label="Email" htmlFor="email">
              <TextInput
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </Field>
            <Field
              label="Password"
              htmlFor="password"
              hint={mode === "register" ? "At least 8 characters" : undefined}
              error={error}
            >
              <TextInput
                id="password"
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                placeholder={mode === "login" ? "Enter your password" : "At least 8 characters"}
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
            <Button type="submit" disabled={busy} className="w-full">
              {mode === "login" ? "Sign in" : "Create account"}
            </Button>
            <div className="flex flex-wrap items-center justify-between gap-4 pt-1">
              {mode === "login" ? (
                <>
                  <Link
                    href="/forgot-password"
                    className="font-label text-label-md text-primary hover:underline"
                  >
                    Forgot password?
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setMode("register");
                      setError("");
                    }}
                    className="font-label text-label-md text-primary hover:underline"
                  >
                    Create account
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setError("");
                  }}
                  className="mx-auto font-label text-label-md text-primary hover:underline"
                >
                  Already have an account? Sign in
                </button>
              )}
            </div>
          </form>
        </div>
      </div>
      <footer className="pt-8 text-center">
        <p className="font-body text-body-sm text-on-surface-variant">
          PlanWise AI is a consumer finance prototype. No real money or brokerage
          accounts are connected.
        </p>
      </footer>
    </main>
  );
}
