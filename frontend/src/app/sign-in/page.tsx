import type { Metadata } from "next";

import { SignInForm } from "@/components/sign-in-form";
import { Panel } from "@/components/ui";

export const metadata: Metadata = { title: "Sign in · ZIVA" };

export default function SignInPage() {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <p className="text-2xl font-bold tracking-wide">ZIVA</p>
          <p className="mt-1 text-sm text-text/60">ZIIV Technologies</p>
        </div>
        <Panel>
          <h1 className="mb-5 text-lg font-semibold">Sign in</h1>
          <SignInForm />
        </Panel>
      </div>
    </main>
  );
}
