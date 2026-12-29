import { ProjectsView } from "@/components/projects/projects-view";
import { SignedIn } from "@/lib/session";

export default function ProjectsPage() {
  return (
    <SignedIn>
      <ProjectsView />
    </SignedIn>
  );
}
