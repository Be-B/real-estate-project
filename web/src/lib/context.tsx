import { createContext, useContext } from "react";
import type { WorkbenchData } from "./data";

export const WorkbenchContext = createContext<WorkbenchData | null>(null);

export function useWorkbench(): WorkbenchData {
  const value = useContext(WorkbenchContext);
  if (!value) throw new Error("WorkbenchContext missing");
  return value;
}
