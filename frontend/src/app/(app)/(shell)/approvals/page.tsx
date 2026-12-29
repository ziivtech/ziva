import { ApprovalsView } from "@/components/approvals/approvals-view";
import { SignedIn } from "@/lib/session";

export default function ApprovalsPage() {
  return (
    <SignedIn>
      <ApprovalsView />
    </SignedIn>
  );
}
