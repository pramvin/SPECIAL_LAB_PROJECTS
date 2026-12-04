"use client";

import Link from "next/link";
import { useState } from "react";
import { LogoMark } from "@/components/brand/Logo";
import { Button } from "@/components/ui/Button";
import { Field, TextInput } from "@/components/ui/Field";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await fetch("/api/auth/forgot-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const body = await res.json().catch(() => null);
      if (!res.ok) {
        setError(
          typeof body?.detail === "string"
            ? body.detail
            : "Could not request a reset link. Please try again later.",
        );
        return;
      }
      setMessage(
        body?.message ??
          "If an account exists for that email, reset instructions will be sent.",
      );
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
                Forgot password?
              </h1>
              <p className="font-body text-body-md text-on-surface-variant">
                Enter your account email. If it exists, we will send reset
                instructions.
              </p>
            </div>
          </div>
          <form onSubmit={submit} className="flex flex-col gap-5">
            <Field label="Email" htmlFor="email" error={error}>
              <TextInput
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                required
                maxLength={254}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </Field>
            {message && (
              <p role="status" className="font-body text-body-sm text-on-surface">
                {message}
              </p>
            )}
            <Button type="submit" disabled={busy} className="w-full">
              {busy ? "Sending…" : "Request reset link"}
            </Button>
            <Link
              href="/login"
              className="text-center font-label text-label-md text-primary hover:underline"
            >
              Back to sign in
            </Link>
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
