import type { ComponentType } from "react";
import { Step0Overview } from "./Step0Overview";
import { Step1Collection } from "./Step1Collection";
import { Step2Quality } from "./Step2Quality";
import { Step3Eda } from "./Step3Eda";
import { Step4Text } from "./Step4Text";
import { Step5Rq1 } from "./Step5Rq1";
import { Step6Models } from "./Step6Models";
import { Step7Clusters } from "./Step7Clusters";
import { Step8Decision } from "./Step8Decision";
import { Step9Conclusion } from "./Step9Conclusion";
import { Step10StudyV2 } from "./Step10StudyV2";

/** Index = step number in lib/steps.ts. */
export const STEP_COMPONENTS: ComponentType[] = [
  Step0Overview,
  Step1Collection,
  Step2Quality,
  Step3Eda,
  Step4Text,
  Step5Rq1,
  Step6Models,
  Step7Clusters,
  Step8Decision,
  Step9Conclusion,
  Step10StudyV2,
];
