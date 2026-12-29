import { AuditView } from "@/components/activity/audit-view";
import { SignedIn } from "@/lib/session";

export default function AuditPage() {
  return (
    <SignedIn>
      <AuditView />
    </SignedIn>
  );
}
