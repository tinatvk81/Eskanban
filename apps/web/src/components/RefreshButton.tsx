"use client";

import { useTransition } from "react";
import { useRouter } from "next/navigation";
import type { Messages } from "@/i18n/messages/types";

export function RefreshButton({ t }: { t: Messages }) {
  const l = t.listings;
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  return (
    <button
      type="button"
      className="files-btn"
      disabled={pending}
      onClick={() => startTransition(() => router.refresh())}
    >
      {pending ? l.refreshing : l.refresh}
    </button>
  );
}
