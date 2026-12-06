import { useEffect, useState } from "react";
import { createHashRouter, Navigate, RouterProvider, useLocation } from "react-router";
import { TermProvider } from "@/components/easy";
import { Deck } from "@/components/Shell";
import { Explore } from "@/explore/Explore";
import { GlossaryPage } from "@/glossary/GlossaryPage";
import { LabelPage } from "@/label/LabelPage";
import { WorkbenchContext } from "@/lib/context";
import { loadWorkbench, type WorkbenchData } from "@/lib/data";
import { isLabelHash } from "@/lib/labeling";

function KeepSearch({ to }: { to: string }) {
  const { search } = useLocation();
  return <Navigate to={to + search} replace />;
}

const router = createHashRouter([
  { path: "/", element: <KeepSearch to="/step/0" /> },
  { path: "/step/:n", element: <Deck /> },
  { path: "/explore", element: <KeepSearch to="/explore/market" /> },
  { path: "/explore/:tab", element: <Explore /> },
  { path: "/glossary", element: <GlossaryPage /> },
  { path: "/label", element: <LabelPage /> },
  { path: "*", element: <KeepSearch to="/step/0" /> },
]);

/** The labeling page stands alone: it needs no workbench data and only the local API. */
function useLabelRoute() {
  const [label, setLabel] = useState(() => isLabelHash(window.location.hash));
  useEffect(() => {
    const onChange = () => setLabel(isLabelHash(window.location.hash));
    window.addEventListener("hashchange", onChange);
    window.addEventListener("popstate", onChange);
    return () => {
      window.removeEventListener("hashchange", onChange);
      window.removeEventListener("popstate", onChange);
    };
  }, []);
  return label;
}

export function App() {
  const labelRoute = useLabelRoute();
  const [data, setData] = useState<WorkbenchData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    loadWorkbench()
      .then((d) => alive && setData(d))
      .catch((e: unknown) => alive && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      alive = false;
    };
  }, []);

  if (labelRoute) return <LabelPage />;
  if (error) {
    return (
      <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-4 px-4">
        <h1 className="text-2xl font-semibold text-ink">분석 자료를 불러오지 못했습니다</h1>
        <p className="text-ink-2">{error}</p>
        <p className="text-sm text-muted">
          저장소 루트에서 <code className="rounded bg-surface-2 px-1.5 py-0.5">uv run python scripts/export_web_data.py</code>를
          실행해 <code className="rounded bg-surface-2 px-1.5 py-0.5">web/public/data/</code>를 만든 뒤 다시 여세요.
        </p>
      </main>
    );
  }
  if (!data) {
    return (
      <main className="flex min-h-dvh items-center justify-center" aria-busy="true">
        <p className="text-sm text-muted">분석 자료를 불러오는 중…</p>
      </main>
    );
  }
  return (
    <WorkbenchContext.Provider value={data}>
      <TermProvider>
        <RouterProvider router={router} />
      </TermProvider>
    </WorkbenchContext.Provider>
  );
}
