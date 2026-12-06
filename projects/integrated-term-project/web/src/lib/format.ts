const nf0 = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nf3 = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

type Maybe = number | null | undefined;
const ok = (v: Maybe): v is number => typeof v === "number" && Number.isFinite(v);

export const fmt = {
  int: (v: Maybe) => (ok(v) ? nf0.format(v) : "—"),
  d1: (v: Maybe) => (ok(v) ? nf1.format(v) : "—"),
  d2: (v: Maybe) => (ok(v) ? nf2.format(v) : "—"),
  d3: (v: Maybe) => (ok(v) ? nf3.format(v) : "—"),
  pct1: (v: Maybe) => (ok(v) ? `${nf1.format(v)}%` : "—"),
  pct2: (v: Maybe) => (ok(v) ? `${nf2.format(v)}%` : "—"),
  /** 0..1 share → % */
  share1: (v: Maybe) => (ok(v) ? `${nf1.format(v * 100)}%` : "—"),
  share2: (v: Maybe) => (ok(v) ? `${nf2.format(v * 100)}%` : "—"),
  pp2: (v: Maybe) => (ok(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf2.format(Math.abs(v))}%p` : "—"),
  pp3: (v: Maybe) => (ok(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf3.format(Math.abs(v))}%p` : "—"),
  signed2: (v: Maybe) => (ok(v) ? `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf2.format(Math.abs(v))}` : "—"),
  p: (v: Maybe) => (!ok(v) ? "—" : v < 0.001 ? "< 0.001" : nf3.format(v)),
  /** won → 만원 */
  manwon: (won: Maybe) => (ok(won) ? `${nf0.format(won / 10_000)}만원` : "—"),
  ci: (ci: [number, number] | null | undefined, digits = 2) =>
    ci ? `[${ci[0].toFixed(digits)}, ${ci[1].toFixed(digits)}]` : "보류",
};

export function monthLabel(month: string) {
  const [y, m] = month.split("-");
  return `${y}.${m}`;
}
