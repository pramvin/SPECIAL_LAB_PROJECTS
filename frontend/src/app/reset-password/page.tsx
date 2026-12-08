"use client";

import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { LogoMark } from "@/components/brand/Logo";
import { Button } from "@/components/ui/Button";
import { Field, TextInput } from "@/components/ui/Field";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setMessage("");
    if (password !== confirmPassword) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const res = await fetch("/api/auth/reset-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: password }),
      });
      const body = await res.json().catch(() => null);
      if (!res.ok) {
        setError(
          typeof body?.detail === "string"
            ? body.detail
            : "Could not reset your password. Request a new link.",
        );
        return;
      }
      setMessage(body?.message ?? "Password updated. Please sign in again.");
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
                Set a new password
              </h1>
              <p className="font-body text-body-md text-on-surface-variant">
                Choose a new password for your account.
              </p>
            </div>
          </div>
          <form onSubmit={submit} className="flex flex-col gap-5">
            {!token && (
              <p role="alert" className="font-body text-body-sm text-negative">
                This reset link is missing its token. Request a new one.
              </p>
            )}
            <Field
              label="New password"
              htmlFor="password"
              hint="Use at least 8 characters."
              error={error}
            >
              <TextInput
                id="password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
            <Field label="Confirm new password" htmlFor="confirm-password">
              <TextInput
                id="confirm-password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                maxLength={128}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            </Field>
            {message && (
              <p role="status" className="font-body text-body-sm text-on-surface">
                {message}
              </p>
            )}
            <Button
              type="submit"
              disabled={busy || !token || Boolean(message)}
              className="w-full"
            >
              {busy ? "Updating…" : "Update password"}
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

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-surface">
          Loading…
        </main>
      }
    >
      <ResetPasswordForm />
    </Suspense>
  );
}
