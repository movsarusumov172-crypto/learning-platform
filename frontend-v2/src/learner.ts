import { useCallback, useEffect, useRef, useState } from "react";
import { getAccount } from "./api/auth";
import { errorText } from "./api/http";
import { ensureLearner, getGamification, getPreferences, listPaths } from "./api/learning";
import type { Account, Gamification, LearningPath, Preferences } from "./api/types";

export type Learner = {
  account: Account | null;
  preferences: Preferences;
  paths: LearningPath[];
  gamification: Gamification;
};

/** Everything about the learner comes from the server; nothing is kept in the browser. */
export function useLearner() {
  const [learner, setLearner] = useState<Learner | null>(null);
  const [loadError, setLoadError] = useState("");
  const loadVersion = useRef(0);

  const reload = useCallback(async () => {
    const version = ++loadVersion.current;
    try {
      await ensureLearner();
      const [account, preferences, paths, gamification] = await Promise.all([
        getAccount(),
        getPreferences(),
        listPaths(),
        getGamification(),
      ]);
      if (version !== loadVersion.current) return;
      setLearner({ account, preferences, paths, gamification });
      setLoadError("");
    } catch (error) {
      if (version !== loadVersion.current) return;
      setLoadError(`Не удалось загрузить данные. ${errorText(error)}`);
    }
  }, []);

  useEffect(() => {
    void reload();
    return () => { loadVersion.current += 1; };
  }, [reload]);

  return { learner, loadError, reload, setLearner };
}

export function displayName(learner: Learner): string {
  return learner.account?.name ?? learner.preferences.display_name ?? "Ученик";
}

/** The course the app opens by default: the newest one that is not failed. */
export function defaultPath(paths: LearningPath[]): LearningPath | null {
  const usable = paths.filter((path) => path.status !== "failed");
  return usable.length ? usable[usable.length - 1] : null;
}

export function pathLessons(path: LearningPath) {
  return path.stages.flatMap((stage) => stage.lessons);
}

export function pathProgress(path: LearningPath | null): { done: number; percent: number } {
  if (!path) return { done: 0, percent: 0 };
  const lessons = pathLessons(path);
  const done = lessons.filter((lesson) => lesson.status === "completed").length;
  return { done, percent: lessons.length ? Math.round((done / lessons.length) * 100) : 0 };
}
