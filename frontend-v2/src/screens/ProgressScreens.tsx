import { ArrowRight, CalendarDays, Check, LockKeyhole, Trophy, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { errorText } from "../api/http";
import { getHistory } from "../api/learning";
import type { HistoryItem, LearningPath, MapLesson } from "../api/types";
import { Empty, ErrorBanner, PageHeader, ProgressCard } from "../components/common";
import { KnowledgeMap } from "../components/KnowledgeMap";
import { displayName, pathLessons, pathProgress, type Learner } from "../learner";

type MapProps = {
  path: LearningPath | null;
  mobile: boolean;
  onOpenLesson: (lesson: MapLesson) => void;
  onChooseCourse: () => void;
};

export function MapScreen({ path, mobile, onOpenLesson, onChooseCourse }: MapProps) {
  if (!path) {
    return (
      <>
        <PageHeader title="Карта знаний" text="Здесь появится твой маршрут." />
        <Empty text="Маршрута пока нет." action="Выбрать курс" onClick={onChooseCourse} />
      </>
    );
  }
  const lessons = pathLessons(path);
  return (
    <>
      <PageHeader
        title="Карта знаний"
        text={`${path.title} · выбирай тему и двигайся в своём темпе`}
      />
      <section className="panel full-map">
        <KnowledgeMap lessons={lessons} selectedId={null} mobile={mobile} onSelect={onOpenLesson} />
      </section>
      <div className="map-list">
        {lessons.map((lesson, index) => (
          <button
            key={lesson.id}
            disabled={lesson.status === "locked"}
            onClick={() => onOpenLesson(lesson)}
          >
            <span className={lesson.status === "completed" ? "done-icon" : "node-icon"}>
              {lesson.status === "completed" ? <Check size={18} aria-hidden="true" /> : index + 1}
            </span>
            <span>
              <strong>{lesson.title}</strong>
              <small>{LESSON_STATE[lesson.status]}</small>
            </span>
            {lesson.status === "locked" ? (
              <LockKeyhole size={18} aria-hidden="true" />
            ) : (
              <ArrowRight size={18} aria-hidden="true" />
            )}
          </button>
        ))}
      </div>
    </>
  );
}

const LESSON_STATE: Record<MapLesson["status"], string> = {
  completed: "Пройдено",
  available: "Открыть урок",
  in_progress: "Продолжить",
  locked: "Откроется после предыдущего урока",
};

const DATE_FORMAT = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long" });

export function HistoryScreen({ onOpenMap }: { onOpenMap: () => void }) {
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getHistory()
      .then(setItems)
      .catch((cause: unknown) => setError(`Не удалось загрузить историю. ${errorText(cause)}`));
  }, []);

  return (
    <>
      <PageHeader title="История занятий" text="Твои последние шаги в обучении." />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="panel list-panel">
        {items === null && !error && <p role="status">Загружаем историю…</p>}
        {items?.length === 0 && (
          <Empty text="Пока нет завершённых занятий." action="Открыть карту" onClick={onOpenMap} />
        )}
        {items?.map((item) => (
          <div className="history-row" key={item.lesson_id}>
            <CalendarDays size={20} aria-hidden="true" />
            <span>
              {item.lesson_title} · {item.course_title}
              <small> {DATE_FORMAT.format(new Date(item.completed_at * 1000))}</small>
            </span>
            <Check size={18} aria-hidden="true" />
          </div>
        ))}
      </section>
    </>
  );
}

export function AchievementsScreen({ learner }: { learner: Learner }) {
  const { gamification } = learner;
  const summary = [
    `Уровень ${gamification.level}`,
    `${gamification.xp} XP`,
    `серия ${gamification.current_streak} дн.`,
  ].join(" · ");
  return (
    <>
      <PageHeader title="Достижения" text={summary} />
      <div className="course-grid">
        {gamification.achievements.map((achievement) => (
          <div className="panel achievement" key={achievement.id}>
            <Trophy size={27} aria-hidden="true" />
            <h2>{achievement.title}</h2>
            <p>Получено</p>
          </div>
        ))}
      </div>
      {gamification.achievements.length === 0 && (
        <p className="muted">Пройди первый урок, чтобы получить первое достижение.</p>
      )}
    </>
  );
}

type ProfileProps = {
  learner: Learner;
  path: LearningPath | null;
  onAuth: () => void;
  onSettings: () => void;
  onOpenMap: () => void;
  onAchievements: () => void;
};

export function ProfileScreen({ learner, path, onAuth, onSettings, onOpenMap, onAchievements }: ProfileProps) {
  const progress = pathProgress(path);
  const account = learner.account;
  return (
    <>
      <PageHeader title="Профиль" text="Твой путь и результаты обучения." />
      <div className="profile-layout">
        <section className="panel profile-card">
          <span className="avatar large">
            <UserRound aria-hidden="true" />
          </span>
          <h2>{displayName(learner)}</h2>
          <p>
            {account
              ? account.email
              : "Гостевой режим: прогресс хранится на сервере для этого браузера"}
          </p>
          <button className="outline" onClick={account ? onSettings : onAuth}>
            {account ? "Настройки профиля" : "Войти или зарегистрироваться"}
          </button>
          <button className="outline profile-achievements" onClick={onAchievements}><Trophy size={17} aria-hidden="true" /> Мои достижения</button>
        </section>
        <ProgressCard
          percent={progress.percent}
          done={progress.done}
          level={learner.gamification.level}
          achievements={learner.gamification.achievements.length}
          onClick={onOpenMap}
        />
      </div>
    </>
  );
}
