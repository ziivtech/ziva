import { Suspense } from "react";

import { ProjectView } from "@/components/projects/project-view";
import { SignedIn } from "@/lib/session";

/** The project id is only known at request time, so it is read inside Suspense. */
export default function ProjectPage({ params }: PageProps<"/projects/[projectId]">) {
  return (
    <SignedIn>
      <Suspense fallback={<p className="text-text/70">Loading project…</p>}>
        {params.then(({ projectId }) => (
          <ProjectView projectId={projectId} />
        ))}
      </Suspense>
    </SignedIn>
  );
}
