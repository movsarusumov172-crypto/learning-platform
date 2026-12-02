import type { SceneContent } from "@/content/types";
import { DraftScene } from "./draft/draft-scene";
import { FinaleScene } from "./finale/finale-scene";
import { FlowScene } from "./flow/flow-scene";
import { ListScene } from "./list/list-scene";
import { PointScene } from "./point/point-scene";
import type { SceneMode } from "./scene-props";
import { StatementScene } from "./statement/statement-scene";

interface RenderSceneOptions {
  content: SceneContent;
  step: number;
  mode: SceneMode;
}

export function renderScene({ content, step, mode }: RenderSceneOptions) {
  switch (content.kind) {
    case "point":
      return <PointScene content={content} step={step} mode={mode} />;
    case "statement":
      return <StatementScene content={content} step={step} mode={mode} />;
    case "list":
      return <ListScene content={content} step={step} mode={mode} />;
    case "flow":
      return <FlowScene content={content} step={step} mode={mode} />;
    case "finale":
      return <FinaleScene content={content} step={step} mode={mode} />;
    case "draft":
      return <DraftScene content={content} step={step} mode={mode} />;
  }
}
