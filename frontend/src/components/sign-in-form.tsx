"use client";

import { useState, type FormEvent } from "react";

import { Button, ErrorNote, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { safeNextPath } from "@/lib/navigation";

export function SignInForm() {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSubmitting(true);
    setError(null);
    try {
      await api("/auth/login", {
        method: "POST",
        json: {
          email: String(form.get("email") ?? ""),
          password: String(form.get("password") ?? ""),
          code: String(form.get("code") ?? "").replace(/\s/g, ""),
        },
      });
      const next = new URLSearchParams(window.location.search).get("next");
      window.location.assign(safeNextPath(next));
    } catch (caught) {
      setError(
        caught instanceof ApiError && caught.status !== 422
          ? caught.message
          : "Check your details: the code must be 6 digits.",
      );
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <TextField id="email" name="email" label="Email" type="email" autoComplete="username" required />
      <TextField
        id="password"
        name="password"
        label="Password"
        type="password"
        autoComplete="current-password"
        required
      />
      <TextField
        id="code"
        name="code"
        label="Authenticator code"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d{6}"
        maxLength={6}
        placeholder="6 digits"
        required
      />
      {error && <ErrorNote>{error}</ErrorNote>}
      <Button type="submit" disabled={submitting} className="mt-2 w-full">
        {submitting ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}
