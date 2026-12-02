import { ArrowRight, BookOpen, Code2, Globe, Network, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { errorText } from "../api/http";
import { createPath, getPath } from "../api/learning";
import type { Direction, LearningPath, Level } from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";
import { GenerationState } from "../components/GenerationState";

// How often the generating screen asks whether the AI finished the course.
const GENERATION_POLL_MS = 3000;

const LEVELS: { value: Level; label: string }[] = [
  { value: "beginner", label: "Начинаю с нуля" },
  { value: "intermediate", label: "Уже знаю основы" },
  { value: "advanced", label: "Уверенно разбираюсь" },
];
const GOAL_SUGGESTIONS = ["Освоить основы", "Применять на практике", "Для работы"];

export function DirectionIcon({ id }: { id: string }) {
  if (id === "programming") return <Code2 aria-hidden="true" />;
  if (id === "english") return <Globe aria-hidden="true" />;
  if (id === "neural-networks") return <Network aria-hidden="true" />;
  return <BookOpen aria-hidden="true" />;
}

export type Draft = { directionId: string | null; topic: string };

export const courseGroups: Partial<Record<string, { title: string; courses: Draft[] }>> = {
  programming: {
    title: "Программирование",
    courses: [
      { directionId: "programming", topic: "Python" },
      { directionId: null, topic: "JavaScript" },
      { directionId: null, topic: "Rust" },
      { directionId: null, topic: "C#" },
    ],
  },
  english: {
    title: "Языки",
    courses: [
      { directionId: "english", topic: "Английский язык" },
      { directionId: null, topic: "Русский язык" },
      { directionId: null, topic: "Арабский язык" },
      { directionId: null, topic: "Испанский язык" },
      { directionId: null, topic: "Французский язык" },
    ],
  },
};

type CoursesProps = {
  directions: Direction[];
  paths: LearningPath[];
  currentPathId: string | null;
  onChoose: (draft: Draft) => void;
  onOpenPath: (path: LearningPath) => void;
};

export function CoursesScreen({
  directions,
  paths,
  currentPathId,
  onChoose,
  onOpenPath,
}: CoursesProps) {
  return (
    <>
      <PageHeader title="Курсы и направления" />
      <div className="catalog-grid">
        {directions.map((direction) => {
          const group = courseGroups[direction.id];
          if (!group) return null;
          return (
            <section className="catalog-group" key={direction.id} aria-labelledby={`course-group-${direction.id}`}>
              <h2 id={`course-group-${direction.id}`}>
                <DirectionIcon id={direction.id} /> {group.title}
              </h2>
              <ul>
                {group.courses.map((course) => (
                  <li key={course.topic}>
                    <button className="catalog-item" onClick={() => onChoose(course)}>
                      {course.topic} <ArrowRight size={16} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
      <section className="catalog-other" aria-label="Другие направления">
        {directions.filter(({ id }) => !courseGroups[id]).map((direction) => (
          <button
            className="outline"
            key={direction.id}
            onClick={() => onChoose({ directionId: direction.id, topic: direction.title })}
          >
            <DirectionIcon id={direction.id} /> {direction.title}
          </button>
        ))}
        <button className="outline" onClick={() => onChoose({ directionId: null, topic: "" })}>
          <Plus size={17} aria-hidden="true" /> Своя тема
        </button>
      </section>
      {paths.length > 0 && (
        <>
          <PageHeader
            title="Мои маршруты"
            text="Курсы сохранены на сервере для твоего аккаунта или этого браузера."
          />
          <div className="map-list">
            {paths.map((path) => (
              <button key={path.id} onClick={() => onOpenPath(path)}>
                <span className="node-icon">
                  <BookOpen size={18} aria-hidden="true" />
                </span>
                <span>
                  <strong>{path.title}</strong>
                  <small>{path.id === currentPathId ? "Текущий маршрут" : "Открыть карту"}</small>
                </span>
                <ArrowRight size={18} aria-hidden="true" />
              </button>
            ))}
          </div>
        </>
      )}
    </>
  );
}

type PersonalizeProps = {
  draft: Draft;
  directions: Direction[];
  onCreated: (path: LearningPath) => void;
};

export function PersonalizeScreen({ draft, directions, onCreated }: PersonalizeProps) {
  const [topic, setTopic] = useState(draft.topic);
  const [level, setLevel] = useState<Level>("beginner");
  const [goal, setGoal] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  async function create() {
    const cleanTopic = topic.trim();
    const match = directions.find(
      (direction) => direction.title.toLowerCase() === cleanTopic.toLowerCase(),
    );
    setCreating(true);
    setError("");
    try {
      const path = await createPath({
        directionId: match?.id ?? (cleanTopic === draft.topic ? draft.directionId : null),
        topic: cleanTopic,
        level,
        // The backend needs a goal; the form leaves it optional.
        goal: goal.trim() || `Изучить тему «${cleanTopic}»`,
      });
      onCreated(path);
    } catch (cause) {
      setError(errorText(cause));
      setCreating(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Твой учебный маршрут"
        text="Несколько деталей помогут настроить обучение под тебя."
      />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="panel form-panel">
        <label>
          Что ты хочешь изучить?
          <input
            value={topic}
            maxLength={120}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="Например, история архитектуры"
          />
        </label>
        {level !== "beginner" && (
          <p>Перед курсом нужно пройти три проверки знаний по семь заданий.</p>
        )}
        <fieldset className="level-choice">
          <legend>Текущий уровень</legend>
          <div className="level-options">
            {LEVELS.map((option, index) => (
              <label key={option.value} className={`level-option ${level === option.value ? "selected" : ""}`}>
                <input type="radio" name="level" value={option.value} checked={level === option.value} onChange={() => setLevel(option.value)} />
                <span className="level-symbol" aria-hidden="true">{index === 0 ? "○" : index === 1 ? "◐" : "●"}</span>
                <span className="level-option-copy"><strong>{option.label}</strong><small>{index === 0 ? "Начну с основ" : index === 1 ? "Есть базовые знания" : "Хочу углубить знания"}</small></span>
                <span className="level-check" aria-hidden="true">{level === option.value ? "✓" : ""}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label>
          Твоя цель <span className="muted">необязательно</span>
          <textarea
            value={goal}
            maxLength={500}
            onChange={(event) => setGoal(event.target.value)}
            placeholder="Чему ты хочешь научиться?"
          />
        </label>
        <div className="chips">
          {GOAL_SUGGESTIONS.map((suggestion) => (
            <button key={suggestion} onClick={() => setGoal(suggestion)}>
              {suggestion}
            </button>
          ))}
        </div>
        <button
          className="primary"
          disabled={!topic.trim() || creating}
          onClick={() => void create()}
        >
          {creating ? "Создаём маршрут…" : "Создать маршрут"}{" "}
          <ArrowRight size={17} aria-hidden="true" />
        </button>
      </section>
    </>
  );
}

type GeneratingProps = {
  path: LearningPath;
  onReady: (path: LearningPath) => void;
  onBack: () => void;
};

/** Waits while the AI builds the outline and first lesson in the background. */
export function GeneratingScreen({ path, onReady, onBack }: GeneratingProps) {
  const [failed, setFailed] = useState("");

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    async function poll() {
      try {
        const current = await getPath(path.id);
        if (cancelled) return;
        if (current.status === "generating") {
          timer = window.setTimeout(() => void poll(), GENERATION_POLL_MS);
          return;
        }
        if (current.status === "failed") {
          setFailed("Не получилось собрать курс по этой теме. Попробуй ещё раз.");
          return;
        }
        onReady(current);
      } catch (cause) {
        if (cancelled) return;
        setFailed(errorText(cause));
      }
    }
    void poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [path.id, onReady]);

  if (failed) {
    return (
      <>
        <ErrorBanner text={failed} onClose={onBack} />
        <button className="outline" onClick={onBack}>
          Вернуться к выбору темы
        </button>
      </>
    );
  }
  return (
    <GenerationState
      variant="course"
      title="Собираем твой маршрут"
      description={`Подбираем темы для «${path.topic}» и готовим первый урок.`}
      note="Маршрут останется в списке курсов, если вернёшься позже."
    />
  );
}
