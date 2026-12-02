export const maxTopicLength = 200;
export type DiagnosticLevel = "easy" | "normal" | "hard";
export type DiagnosticSelection = DiagnosticLevel | "start_from_zero" | "";

export const levels = [
  {
    value: "beginner",
    title: "Начинаю с нуля",
    description: "Пойдём от основ, без сложных терминов",
    icon: "○",
  },
  {
    value: "intermediate",
    title: "Уже кое-что знаю",
    description: "Закроем пробелы и добавим практику",
    icon: "◐",
  },
  {
    value: "advanced",
    title: "Хочу углубиться",
    description: "Сосредоточимся на сложных задачах",
    icon: "●",
  },
] as const;

export type LearningDraft = {
  version: 1;
  category: string;
  topic: string;
  level: (typeof levels)[number]["value"] | "";
  diagnosticLevel: DiagnosticSelection;
  goal: string;
  source?: { directionId: string; specializationId: string | null };
  pathId?: string;
  courseReady?: boolean;
};
export const emptyDraft: LearningDraft = {
  version: 1,
  category: "",
  topic: "",
  level: "",
  diagnosticLevel: "",
  goal: "",
};
export const draftKey = "learning-platform:onboarding:v1";

export function readDraft(raw: string | null): LearningDraft | null {
  if (!raw) return null;
  try {
    const data: unknown = JSON.parse(raw);
    if (typeof data !== "object" || data === null) return null;
    const d = data as Record<string, unknown>;
    if (
      d.version !== 1 ||
      typeof d.category !== "string" ||
      typeof d.topic !== "string" ||
      typeof d.goal !== "string" ||
      typeof d.level !== "string" ||
      !["", ...levels.map((level) => level.value)].includes(d.level)
    )
      return null;
    if (!d.category.trim()) return null;
    const source = d.source as Record<string, unknown> | undefined;
    return {
      version: 1,
      category: d.category,
      topic: d.topic.slice(0, maxTopicLength),
      level: d.level as LearningDraft["level"],
      diagnosticLevel: (["easy", "normal", "hard", "start_from_zero", ""] as const).includes(d.diagnosticLevel as DiagnosticSelection)
        ? d.diagnosticLevel as DiagnosticSelection
        : d.courseReady === true && typeof d.pathId === "string" && d.pathId
          ? "start_from_zero"
          : "",
      goal: d.goal.slice(0, 600),
      source:
        source &&
        typeof source === "object" &&
        source.directionId === d.category &&
        (typeof source.specializationId === "string" ||
          source.specializationId === null)
          ? {
              directionId: d.category,
              specializationId: source.specializationId,
            }
          : undefined,
      pathId: typeof d.pathId === "string" && d.pathId ? d.pathId : undefined,
      courseReady:
        typeof d.pathId === "string" &&
        Boolean(d.pathId) &&
        d.courseReady === true,
    };
  } catch {
    return null;
  }
}
