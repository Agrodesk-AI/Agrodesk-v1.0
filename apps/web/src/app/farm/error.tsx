"use client";

import { ErrorState } from "@/components/ui/screen-state";

export default function WorkspaceError({ reset }: { reset: () => void }) {
  return <ErrorState onRetry={reset} />;
}
