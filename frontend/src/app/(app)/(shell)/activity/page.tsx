import { ActivityView } from "@/components/activity/activity-view";
import { SignedIn } from "@/lib/session";

export default function ActivityPage() {
  return (
    <SignedIn>
      <ActivityView />
    </SignedIn>
  );
}
