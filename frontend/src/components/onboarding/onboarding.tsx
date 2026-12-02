"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  Plus,
  Target,
  X,
} from "lucide-react";
import { Button, Notice } from "@/components/ui";
import { SavedCourse } from "@/components/onboarding/saved-course";
import { isReadyCourse, type LearningPath } from "@/lib/learning-api";
import {
  draftKey,
  emptyDraft,
  levels,
  maxTopicLength,
  readDraft,
  type LearningDraft,
} from "@/lib/onboarding";
import { useDirections } from "@/lib/use-directions";
import { setMentorTopic } from "@/lib/mentor-context";

const steps = ["Интерес", "Тема", "Уровень", "Цель"];
const startingOptions = [
  { diagnosticLevel: "start_from_zero", level: "beginner", title: "Начинаю с нуля", description: "Без проверки — сразу перейдём к основам", icon: "○" },
  { diagnosticLevel: "easy", level: "beginner", title: "Лёгкая проверка", description: "Покажи, что уже знаешь на базовом уровне", icon: "◔" },
  { diagnosticLevel: "normal", level: "intermediate", title: "Средний уровень", description: "Три коротких урока, чтобы найти пробелы", icon: "◑" },
  { diagnosticLevel: "hard", level: "advanced", title: "Продвинутый уровень", description: "Проверь знания на сложных заданиях", icon: "●" },
] as const;
const subscribeToHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

export function Onboarding() {
  const search = useSearchParams();
  const hydrated = useSyncExternalStore(
    subscribeToHydration,
    clientSnapshot,
    serverSnapshot,
  );
  if (!hydrated) return <p role="status">Готовим первые шаги…</p>;
  return (
    <OnboardingForm
      key={search.toString()}
      category={search.get("direction")}
      topic={search.get("topic")?.trim().slice(0, maxTopicLength) ?? ""}
    />
  );
}

function OnboardingForm({
  category,
  topic,
}: {
  category: string | null;
  topic: string;
}) {
  const [initial] = useState(() => {
    let restored: LearningDraft | null = null;
    let storageError = false;
    try {
      restored = readDraft(localStorage.getItem(draftKey));
    } catch {
      storageError = true;
    }
    const validCategory = Boolean(category?.trim());
    const showSaved =
      !validCategory &&
      Boolean(restored?.topic.trim() && restored.level);
    return {
      draft: validCategory
        ? { ...emptyDraft, category: category!, topic }
        : (restored ?? emptyDraft),
      step: validCategory ? (topic ? 2 : 1) : showSaved ? 3 : 0,
      storageError,
      showSaved,
    };
  });
  const [draft, setDraft] = useState<LearningDraft>(initial.draft);
  const [step, setStep] = useState(initial.step);
  const [saved, setSaved] = useState(initial.showSaved);
  const [storageError, setStorageError] = useState(initial.storageError);
  const { catalog, reload } = useDirections();
  const titleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    titleRef.current?.focus();
  }, [step, saved]);

  const directions = catalog.kind === "ready" ? catalog.directions : [];
  const selectedDirection = directions.find(({ id }) => id === draft.category);
  useEffect(() => {
    setMentorTopic(draft.topic.trim() || selectedDirection?.title || "");
    return () => setMentorTopic(null);
  }, [draft.topic, selectedDirection?.title]);
  const topicOptions =
    selectedDirection &&
    (selectedDirection.specializations.length
      ? selectedDirection.specializations
      : [{ id: null, title: selectedDirection.title }]);
  const valid = [
    Boolean(draft.category),
    Boolean(draft.topic.trim()),
    Boolean(draft.level && draft.diagnosticLevel),
    true,
  ][step];
  function update(patch: Partial<LearningDraft>) {
    setDraft((current) => ({
      ...current,
      ...patch,
      pathId: undefined,
      courseReady: false,
    }));
    setSaved(false);
  }
  function save(goal = draft.goal) {
    const normalized = {
      ...draft,
      topic: draft.topic.trim(),
      goal: goal.trim(),
    };
    try {
      localStorage.setItem(draftKey, JSON.stringify(normalized));
      setDraft(normalized);
      setStorageError(false);
      setSaved(true);
    } catch {
      setStorageError(true);
    }
  }

  const rememberCourse = useCallback(
    (path: LearningPath) => {
      const courseReady = isReadyCourse(path);
      if (
        draft.pathId === path.id &&
        Boolean(draft.courseReady) === courseReady
      )
        return;
      const updated = { ...draft, pathId: path.id, courseReady };
      setDraft(updated);
      try {
        localStorage.setItem(draftKey, JSON.stringify(updated));
        setStorageError(false);
      } catch {
        setStorageError(true);
      }
    },
    [draft],
  );

  return (
    <div className="onboarding-layout">
      <aside className="onboarding-aside">
        <span className="setup-icon">
          <Target size={23} />
        </span>
        <h2>Твой маршрут</h2>
        <p>Расскажи, что хочешь изучить и зачем.</p>
        <ol className="step-list" aria-label="Шаги настройки">
          {steps.map((label, index) => (
            <li
              key={label}
              aria-current={index === step && !saved ? "step" : undefined}
              className={index <= step ? "step-reached" : ""}
            >
              <span>
                {index < step || saved ? <Check size={15} /> : index + 1}
              </span>
              {label}
            </li>
          ))}
        </ol>
        {draft.topic.trim() && (
          <div className="aside-note">
            <span>Твоя тема</span>
            <strong>{draft.topic.trim()}</strong>
          </div>
        )}
      </aside>
      <section className="onboarding-panel" aria-labelledby="onboarding-title">
        <div className="panel-topline">
          <span className="tiny-label">
            {saved
              ? "Черновик готов"
              : `Шаг ${step + 1} из ${steps.length} · ${steps[step]}`}
          </span>
          <Link
            href="/"
            aria-label="Закрыть настройку и вернуться на главную"
            className="close-link"
          >
            <X size={20} />
          </Link>
        </div>
        <div className="step-progress" aria-hidden="true">
          {steps.map((label, index) => (
            <span key={label} className={index <= step ? "filled" : ""} />
          ))}
        </div>
        {saved ? (
          <div className="onboarding-content">
            <span className="success-symbol" aria-hidden="true">
              <Check size={25} />
            </span>
            <h1 ref={titleRef} tabIndex={-1} id="onboarding-title">
              Пожелания сохранены
            </h1>
            <p className="panel-description">
              Твои пожелания сохранены в этом браузере. Можно вернуться и
              изменить их.
            </p>
            <dl className="draft-summary">
              <div>
                <dt>Тема</dt>
                <dd>{draft.topic}</dd>
              </div>
              <div>
                <dt>Уровень</dt>
                <dd>
                  {startingOptions.find((option) => option.diagnosticLevel === draft.diagnosticLevel)?.title ?? levels.find((level) => level.value === draft.level)?.title}
                </dd>
              </div>
              <div>
                <dt>Цель</dt>
                <dd>{draft.goal || "Пока не указана"}</dd>
              </div>
            </dl>
            <SavedCourse draft={draft} onCourse={rememberCourse} />
            <div className="panel-actions">
              <Button
                variant="secondary"
                onClick={() => {
                  setStep(1);
                  setSaved(false);
                }}
              >
                Изменить пожелания
              </Button>
              <Link href="/" className="text-link">
                На главную <ArrowRight size={17} aria-hidden="true" />
              </Link>
            </div>
          </div>
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (!valid) return;
              if (step < 3) setStep(step + 1);
              else save();
            }}
          >
            <div className="onboarding-content">
              <h1 ref={titleRef} tabIndex={-1} id="onboarding-title">
                {
                  [
                    "Что тебе интересно?",
                    "В какую тему погрузимся?",
                    "С какой точки начнём?",
                    "К чему хочешь прийти?",
                  ][step]
                }
              </h1>
              <p className="panel-description">
                {
                  [
                    "Выбери направление. Или предложи что-то своё.",
                    "Выбери тему из каталога или введи свою.",
                    "Это поможет подобрать понятные объяснения и подходящие задания.",
                    "Опиши, где пригодятся новые знания. Чем конкретнее, тем лучше.",
                  ][step]
                }
              </p>
              {step === 0 && (
                <fieldset className="choice-grid">
                  <legend className="sr-only">Направление обучения</legend>
                  {catalog.kind === "loading" && (
                    <p role="status">Загружаем направления…</p>
                  )}
                  {catalog.kind === "error" && (
                    <Button variant="secondary" onClick={reload}>
                      Обновить каталог
                    </Button>
                  )}
                  {[
                    ...directions,
                    {
                      id: "custom",
                      title: "Своя тема",
                    },
                  ].map((topic) => {
                    const TopicIcon = topic.id === "custom" ? Plus : BookOpen;
                    return (
                      <label
                        className={`choice-card ${draft.category === topic.id ? "selected" : ""}`}
                        key={topic.id}
                      >
                        <input
                          type="radio"
                          name="category"
                          value={topic.id}
                          checked={draft.category === topic.id}
                          onChange={() =>
                            update({
                              category: topic.id,
                              topic: "",
                              source: undefined,
                            })
                          }
                        />
                        <span className="choice-icon" aria-hidden="true">
                          <TopicIcon size={19} strokeWidth={1.8} />
                        </span>
                        <span>
                          <strong>{topic.title}</strong>
                        </span>
                        <span className="choice-check" aria-hidden="true">
                          {draft.category === topic.id && (
                            <Check size={13} strokeWidth={2.5} />
                          )}
                        </span>
                      </label>
                    );
                  })}
                </fieldset>
              )}
              {step === 1 && (
                <div className="field-group">
                  {selectedDirection && topicOptions && (
                    <div className="suggestions" aria-label="Темы из каталога">
                      {topicOptions.map((option) => (
                        <button
                          key={option.id ?? selectedDirection.id}
                          className={`chip ${draft.source && draft.source.specializationId === option.id ? "chip-selected" : ""}`}
                          type="button"
                          aria-pressed={Boolean(
                            draft.source &&
                            draft.source.specializationId === option.id,
                          )}
                          onClick={() =>
                            update({
                              topic: option.title,
                              source: {
                                directionId: selectedDirection.id,
                                specializationId: option.id,
                              },
                            })
                          }
                        >
                          {option.title}
                        </button>
                      ))}
                    </div>
                  )}
                  <label className="field-label" htmlFor="topic">
                    {draft.category !== "custom"
                      ? "Тема обучения"
                      : "Чему ты хочешь научиться?"}
                  </label>
                  <input
                    id="topic"
                    name="topic"
                    className="text-input"
                    value={draft.topic}
                    maxLength={maxTopicLength}
                    required
                    onChange={(event) =>
                      update({ topic: event.target.value, source: undefined })
                    }
                    placeholder={`Например, ${selectedDirection?.specializations[0]?.title ?? (selectedDirection?.title.toLowerCase().includes("англ") ? "Разговорный английский" : "интересующая тебя тема")}`}
                    aria-describedby="topic-help"
                  />
                  <p className="field-help" id="topic-help">
                    Можно указать предмет, конкретный навык или вопрос.
                  </p>
                </div>
              )}
              {step === 2 && (
                <fieldset className="level-options">
                  <legend className="sr-only">Текущий уровень знаний</legend>
                  {startingOptions.map((option) => (
                    <label
                      key={option.diagnosticLevel}
                      className={`choice-card level-card ${draft.diagnosticLevel === option.diagnosticLevel ? "selected" : ""}`}
                    >
                      <input
                        type="radio"
                        name="level"
                        value={option.diagnosticLevel}
                        checked={draft.diagnosticLevel === option.diagnosticLevel}
                        onChange={() => update({ level: option.level, diagnosticLevel: option.diagnosticLevel })}
                      />
                      <span className="choice-icon" aria-hidden="true">
                        {option.icon}
                      </span>
                      <span>
                        <strong>{option.title}</strong>
                        <small>{option.description}</small>
                      </span>
                      <span className="choice-check" aria-hidden="true">
                        {draft.diagnosticLevel === option.diagnosticLevel && (
                          <Check size={13} strokeWidth={2.5} />
                        )}
                      </span>
                    </label>
                  ))}
                </fieldset>
              )}
              {step === 3 && (
                <div className="field-group">
                  <label className="field-label" htmlFor="goal">
                    Твоя цель
                  </label>
                  <div className="goal-suggestions" aria-label="Быстрый выбор цели">
                    {["Освоить основы", "Применять знания на практике", "Подготовиться к работе"].map((goal) => (
                      <button key={goal} type="button" className={draft.goal === goal ? "selected" : ""} aria-pressed={draft.goal === goal} onClick={() => update({ goal })}>{goal}</button>
                    ))}
                  </div>
                  <textarea
                    className="text-input"
                    id="goal"
                    name="goal"
                    rows={5}
                    value={draft.goal}
                    maxLength={600}
                    onChange={(event) => update({ goal: event.target.value })}
                    placeholder={selectedDirection?.title.toLowerCase().includes("англ") || draft.topic.toLowerCase().includes("англ") ? "Например, хочу свободно общаться в путешествиях" : selectedDirection?.title.toLowerCase().includes("программ") || /python|программ|код/i.test(draft.topic) ? "Например, хочу создать свой проект и разобраться в коде" : "Например, хочу применить знания в своём проекте"}
                    aria-describedby="goal-help"
                  />
                  <p className="field-help" id="goal-help">
                    Можно выбрать вариант, написать свой или пропустить этот шаг.{" "}
                    <span>{draft.goal.length}/600</span>
                  </p>
                </div>
              )}
            </div>
            <div className="panel-actions">
              {step > 0 ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => setStep(step - 1)}
                >
                  <ArrowLeft size={17} /> Назад
                </Button>
              ) : (
                <Link className="text-link" href="/">
                  <ArrowLeft size={17} /> На главную
                </Link>
              )}
              {step === 3 && <Button type="button" variant="ghost" onClick={() => save("")}>Пропустить</Button>}
              <Button type="submit" disabled={!valid}>
                {step === 3 ? "Сохранить пожелания" : "Продолжить"}
                <ArrowRight size={18} aria-hidden="true" />
              </Button>
            </div>
          </form>
        )}
        {storageError && (
          <Notice tone="error" title="Не удалось сохранить черновик">
            Разреши хранение данных для сайта в браузере и попробуй сохранить
            ещё раз. Введённые данные остаются в форме.
          </Notice>
        )}
      </section>
    </div>
  );
}
