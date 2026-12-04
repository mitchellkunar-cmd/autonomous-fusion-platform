"use client";

import Link from "next/link";
import { useFusionConnection } from "@/lib/fusion-connection";

export default function FusionConnectionBanner() {
  const { connected, url } = useFusionConnection();

  if (connected) {
    return (
      <div className="mb-4 flex items-center gap-2 rounded-card border border-success/20 bg-success/5 px-4 py-2">
        <div className="dot dot-ok" />
        <span className="text-xs text-text-secondary">
          Connected to <span className="font-mono text-text-muted">{url}</span>
        </span>
      </div>
    );
  }

  return (
    <div className="mb-4 flex items-center justify-between gap-3 rounded-card border border-warning/20 bg-warning/5 px-4 py-2">
      <div className="flex items-center gap-2">
        <div className="dot dot-idle" />
        <span className="text-xs text-text-secondary">
          Not connected to Fusion &mdash; this agent needs credentials to run.
        </span>
      </div>
      <Link
        href="/workspace"
        className="text-xs font-medium text-accent hover:underline"
      >
        Connect in Workspace &rarr;
      </Link>
    </div>
  );
}
