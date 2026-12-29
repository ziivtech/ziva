import { AppShell } from "@/components/app-shell";
import { SessionProvider } from "@/lib/session";

/** Every page in this group requires a signed-in user. */
export default function SignedInLayout({ children }: LayoutProps<"/">) {
  return (
    <SessionProvider>
      <AppShell>{children}</AppShell>
    </SessionProvider>
  );
}
