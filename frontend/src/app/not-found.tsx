import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="surface-card mx-auto my-12 max-w-lg p-8 text-center">
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-teal-700">404</p>
      <h1 className="font-display mt-2 text-3xl font-semibold text-slate-900">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500">
        That route does not exist in Hirynex. Jump back to the command center.
      </p>
      <Button className="mt-6" nativeButton={false} render={<Link href="/" />}>
        <ArrowLeft className="size-4" /> Back to Overview
      </Button>
    </div>
  );
}
