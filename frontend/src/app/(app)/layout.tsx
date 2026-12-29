import { SessionProvider } from "@/lib/session";

/** Every page in this group requires a signed-in user. */
export default function SignedInLayout({ children }: LayoutProps<"/">) {
  return <SessionProvider>{children}</SessionProvider>;
}
