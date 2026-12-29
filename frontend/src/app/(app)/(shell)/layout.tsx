import { AppShell } from "@/components/app-shell";

/** Every page except the full-screen command centre sits in the shell with its navigation. */
export default function ShellLayout({ children }: LayoutProps<"/">) {
  return <AppShell>{children}</AppShell>;
}
