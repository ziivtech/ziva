import { Suspense } from "react";

import { ProjectView } from "@/components/projects/project-view";

/** The project id is only known at request time, so it is read inside Suspense. */
export default function ProjectPage({ params }: PageProps<"/projects/[projectId]">) {
  return (
    <Suspense fallback={<p className="text-text/70">Loading project…</p>}>
      {params.then(({ projectId }) => (
        <ProjectView projectId={projectId} />
      ))}
    </Suspense>
  );
}
