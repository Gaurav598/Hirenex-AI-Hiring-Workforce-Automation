"use client";

import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="surface-card mx-auto my-12 max-w-lg p-8 text-center">
      <div className="mx-auto mb-4 flex size-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600">
        <AlertTriangle className="size-6" />
      </div>
      <h2 className="font-display text-2xl font-semibold text-slate-900">Something went wrong</h2>
      <p className="mt-2 text-sm text-slate-500">{error.message || "Unexpected rendering error."}</p>
      <Button className="mt-6" onClick={() => reset()}>
        <RotateCcw className="size-4" /> Try again
      </Button>
    </div>
  );
}
