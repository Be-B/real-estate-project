/** Blind labeling client: items come only from the token-gated local API, never the bundle. */

export type LabelItem = { item_id: string; text: string; label: string };
export type LabelSession = {
  domain: "news" | "youtube";
  annotator: string;
  labels: string[];
  guide: { rules: string[]; examples: { text: string; label: string }[] };
  items: LabelItem[];
  progress: { labeled: number; total: number };
};

export class LabelApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Token from a hash such as `#/label?t=TOKEN`. */
export function tokenFromHash(hash: string): string | null {
  const q = hash.indexOf("?");
  if (q < 0) return null;
  const t = new URLSearchParams(hash.slice(q + 1)).get("t");
  return t && t.trim() ? t.trim() : null;
}

export function isLabelHash(hash: string): boolean {
  return /^#\/label(?:[/?]|$)/.test(hash);
}

/** Index of the first unlabeled item after `from` (wrapping); -1 when every item is labeled. */
export function nextUnlabeled(labels: readonly string[], from: number): number {
  const n = labels.length;
  for (let step = 1; step <= n; step++) {
    const i = (from + step) % n;
    if (!labels[i]) return i;
  }
  return -1;
}

/** Drop the apostrophe the sheet writer adds before =,+,-,@ to stop spreadsheet formulas. */
export function displayText(text: string): string {
  return /^'[=+\-@\t\r]/.test(text) ? text.slice(1) : text;
}

/** Labels 1/2/3 by key; anything else is null. */
export function labelForKey(key: string, labels: readonly string[]): string | null {
  const i = Number(key) - 1;
  return Number.isInteger(i) && i >= 0 && i < labels.length ? labels[i] : null;
}

async function call<T>(input: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(input, { cache: "no-store", ...init });
  } catch {
    throw new LabelApiError("라벨링 서버에 연결하지 못했습니다.", 0);
  }
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    /* proxy or server down: fall through with a generic message */
  }
  if (!res.ok) {
    const message = body && typeof body === "object" && "error" in body ? String((body as { error: unknown }).error) : "라벨링 서버에 연결하지 못했습니다.";
    throw new LabelApiError(message, res.status);
  }
  return body as T;
}

export function fetchSession(token: string): Promise<LabelSession> {
  return call<LabelSession>(`/api/labeling/session?token=${encodeURIComponent(token)}`);
}

export function saveLabel(token: string, itemId: string, label: string) {
  return call<{ ok: true; item_id: string; label: string; progress: { labeled: number; total: number } }>("/api/labeling/label", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, item_id: itemId, label }),
  });
}
