"use client";

import { useState } from "react";
import type { Messages } from "@/i18n/messages/types";

type Props = { t: Messages; password: string };

/**
 * Shows a generated temporary password exactly once, with copy support.
 * The plain value lives only in this component's state; nothing persists it.
 */
export function TempPasswordNotice({ t, password }: Props) {
  const u = t.users;
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(password);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="temp-password" role="status">
      <strong>{u.tempTitle}</strong>
      <code className="temp-password__value" data-testid="temp-password-value">
        {password}
      </code>
      <p>{u.tempIntro}</p>
      <div className="temp-password__actions">
        <button type="button" className="files-btn" onClick={copy}>
          {copied ? u.copied : u.tempCopy}
        </button>
      </div>
    </div>
  );
}