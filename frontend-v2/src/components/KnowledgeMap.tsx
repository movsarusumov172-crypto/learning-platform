import {
  Background,
  Controls,
  ReactFlow,
  useNodesState,
  type Edge,
  type Node,
} from "@xyflow/react";
import { Check, Circle, LockKeyhole } from "lucide-react";
import { useEffect, useMemo } from "react";
import type { MapLesson } from "../api/types";

const STEP_X = 190;
const STEP_Y = 110;

function StatusIcon({ status }: { status: MapLesson["status"] }) {
  if (status === "completed") return <Check size={14} aria-hidden="true" />;
  if (status === "locked") return <LockKeyhole size={14} aria-hidden="true" />;
  return <Circle size={14} aria-hidden="true" />;
}

type MapProps = {
  lessons: MapLesson[];
  selectedId: string | null;
  mobile: boolean;
  onSelect: (lesson: MapLesson) => void;
};

/** The course as a path of lessons; locked lessons cannot be opened. */
export function KnowledgeMap({ lessons, selectedId, mobile, onSelect }: MapProps) {
  const nodes: Node[] = useMemo(
    () =>
      lessons.map((lesson, index) => ({
        id: lesson.id,
        position: mobile
          ? { x: index % 2 ? 175 : 15, y: index * STEP_Y }
          : { x: index * STEP_X, y: index % 2 ? 40 : 140 },
        data: {
          label: (
            <span className="map-label">
              <StatusIcon status={lesson.status} /> {lesson.title}
            </span>
          ),
        },
        className: `map-node ${lesson.status === "completed" ? "done" : ""} ${
          lesson.id === selectedId || lesson.status === "available" ? "active" : ""
        }`,
      })),
    [lessons, selectedId, mobile],
  );
  const edges: Edge[] = useMemo(
    () =>
      lessons.slice(1).map((lesson, index) => ({
        id: `edge-${lesson.id}`,
        source: lessons[index].id,
        target: lesson.id,
        animated: lesson.status === "available" || lesson.status === "in_progress",
        style: { stroke: "#ee8a45", strokeWidth: 2 },
      })),
    [lessons],
  );
  const [localNodes, setLocalNodes, onNodesChange] = useNodesState(nodes);
  useEffect(() => setLocalNodes(nodes), [nodes, setLocalNodes]);

  return (
    <div className="flow">
      <ReactFlow
        nodes={localNodes}
        onNodesChange={onNodesChange}
        edges={edges}
        onNodeClick={(_, node) => {
          const lesson = lessons.find((item) => item.id === node.id);
          if (lesson && lesson.status !== "locked") onSelect(lesson);
        }}
        fitView
        minZoom={0.35}
        maxZoom={2}
        nodesDraggable
        panOnDrag
        zoomOnPinch
        zoomOnScroll
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#33251d" gap={26} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
