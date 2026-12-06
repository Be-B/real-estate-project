import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router";
import { useWorkbench } from "./context";

/** One URL search param, replaced in place so the back button is not flooded. */
export function useParam(key: string): [string | null, (value: string | null) => void] {
  const [params, setParams] = useSearchParams();
  const value = params.get(key);
  const set = useCallback(
    (next: string | null) => {
      setParams(
        (prev) => {
          const copy = new URLSearchParams(prev);
          if (next === null || next === "") copy.delete(key);
          else copy.set(key, next);
          return copy;
        },
        { replace: true },
      );
    },
    [key, setParams],
  );
  return [value, set];
}

export function useParams(): [URLSearchParams, (patch: Record<string, string | null>) => void] {
  const [params, setParams] = useSearchParams();
  const patch = useCallback(
    (values: Record<string, string | null>) =>
      setParams(
        (prev) => {
          const copy = new URLSearchParams(prev);
          for (const [k, v] of Object.entries(values)) {
            if (v === null || v === "") copy.delete(k);
            else copy.set(k, v);
          }
          return copy;
        },
        { replace: true },
      ),
    [setParams],
  );
  return [params, patch];
}

export function numberParam(raw: string | null, fallback: number, min: number, max: number) {
  if (raw === null || raw.trim() === "") return fallback;
  const value = Number(raw);
  return Number.isFinite(value) && value >= min && value <= max ? value : fallback;
}

/** Shared 관심 구 / 기간 filter, validated like ui.py::_sidebar. */
export function useFilters() {
  const { panel } = useWorkbench();
  const [params, patch] = useParams();
  const names = useMemo(() => panel.districts.map((d) => d.name).sort((a, b) => a.localeCompare(b, "ko")), [panel]);
  const months = panel.months;
  const rawGu = params.get("gu");
  const gu = rawGu && names.includes(rawGu) ? rawGu : names[0];
  let start = params.get("start");
  let end = params.get("end");
  if (!start || !months.includes(start)) start = months[0];
  if (!end || !months.includes(end)) end = months[months.length - 1];
  if (start > end) {
    start = months[0];
    end = months[months.length - 1];
  }
  return {
    names,
    months,
    gu,
    start,
    end,
    setGu: (value: string) => patch({ gu: value }),
    setRange: (s: string, e: string) => patch({ start: s, end: e < s ? s : e }),
  };
}
