/** Shapes of the backend responses used by this app (see docs/API_CONTRACT.md). */

export type Level = "beginner" | "intermediate" | "advanced";

export type Direction = { id: string; title: string };

export type LessonStatus = "locked" | "available" | "in_progress" | "completed";
export type MapLesson = { id: string; title: string; status: LessonStatus };
export type MapStage = { id: string; title: string; lessons: MapLesson[] };
export type LearningPath = {
  id: string;
  title: string;
  topic: string;
  current_level: Level;
  learning_goal: string;
  status: "generating" | "active" | "failed" | "completed";
  stages: MapStage[];
};

export type ChoiceOption = { id: string; text: string };
export type LessonBlock =
  | { id: string; type: "theory"; content: { format: "markdown"; body: string } }
  | { id: string; type: "code"; content: { language: string; code: string } }
  | { id: string; type: "multiple_choice"; content: { prompt: string; options: ChoiceOption[] } }
  | {
      id: string;
      type: "text_input";
      content: { prompt: string; placeholder?: string; multiline?: boolean };
    }
  | {
      id: string;
      type: "practice";
      content: { prompt: string; instructions?: string; language?: string };
    }
  | { id: string; type: "widget"; content: { title: string; alt?: string } };
export type PublicLesson = { id: string; path_id: string; title: string; blocks: LessonBlock[] };

export type AnswerValue = { option_id: string } | { text: string };
export type BlockResult = {
  block_id: string;
  is_correct: boolean;
  feedback: string;
  hint: string | null;
};
export type SubmissionResult = {
  status: "completed" | "submitted";
  score: { value: number; maximum: number };
  feedback: string;
  results: BlockResult[];
};

export type Gamification = {
  xp: number;
  level: number;
  level_progress_percent: number;
  current_streak: number;
  best_streak: number;
  achievements: { id: string; title: string }[];
};

export type HistoryItem = {
  path_id: string;
  lesson_id: string;
  lesson_title: string;
  course_title: string;
  completed_at: number;
};

export type MentorMessage = { role: "learner" | "mentor"; text: string; created_at: number };

export type Preferences = {
  display_name: string | null;
  show_mentor: boolean;
  reduce_motion: boolean;
};

export type Account = { email: string; name: string };
