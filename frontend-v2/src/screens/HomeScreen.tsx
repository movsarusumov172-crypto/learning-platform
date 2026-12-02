import { ArrowRight, Code2, Play, Search, Send, Sparkles, Trophy } from "lucide-react";
import { useState } from "react";
import type { Direction, LearningPath, MapLesson } from "../api/types";
import { Empty, ProgressCard } from "../components/common";
import { KnowledgeMap } from "../components/KnowledgeMap";
import { pathLessons, pathProgress, type Learner } from "../learner";
import { courseGroups, DirectionIcon, type Draft } from "./CourseScreens";

type HomeProps = {
  learner: Learner;
  path: LearningPath | null;
  directions: Direction[];
  mobile: boolean;
  onChoose: (draft: Draft) => void;
  onOpenLesson: (lesson: MapLesson) => void;
  onGo: (page: "map" | "profile" | "mentor" | "courses") => void;
};

export function HomeScreen({
  learner,
  path,
  directions,
  mobile,
  onChoose,
  onOpenLesson,
  onGo,
}: HomeProps) {
  const [topic, setTopic] = useState("");
  const lessons = path ? pathLessons(path) : [];
  const next = lessons.find(
    (lesson) => lesson.status === "available" || lesson.status === "in_progress",
  );
  const progress = pathProgress(path);

  return (
    <>
      <section className="hero">
        <p className="eyebrow">ТВОЁ ПРОСТРАНСТВО ЗНАНИЙ</p>
        <h1>
          Что ты хочешь понять <em>сегодня?</em>
        </h1>
        <form
          className="search"
          onSubmit={(event) => {
            event.preventDefault();
            if (topic.trim()) onChoose({ directionId: null, topic: topic.trim() });
          }}
        >
          <Search size={20} aria-hidden="true" />
          <input
            aria-label="Тема обучения"
            value={topic}
            onChange={(event) => setTopic(event.target.value)}
            placeholder="Например: основы Python, история искусства..."
          />
          <button disabled={!topic.trim()}>
            Изучить <ArrowRight size={17} aria-hidden="true" />
          </button>
        </form>
      </section>
      <div className="dashboard">
        <section className="panel map-preview">
          <div className="section-title">
            <h2>
              <Sparkles className="orange" size={18} aria-hidden="true" /> Моя карта знаний
            </h2>
            {path && (
              <button className="subtle" onClick={() => onGo("map")}>
                Открыть карту
              </button>
            )}
          </div>
          {path ? (
            <KnowledgeMap
              lessons={lessons}
              selectedId={null}
              mobile={mobile}
              onSelect={onOpenLesson}
            />
          ) : (
            <Empty
              text="Маршрута пока нет."
              action="Выбрать курс"
              onClick={() => onGo("courses")}
            />
          )}
        </section>
        <div className="side-stack">
          <ProgressCard
            percent={progress.percent}
            done={progress.done}
            level={learner.gamification.level}
            achievements={learner.gamification.achievements.length}
            onClick={() => onGo("profile")}
          />
          {learner.preferences.show_mentor && (
            <section className="panel mentor-card">
              <h2>
                <Sparkles className="orange" size={19} aria-hidden="true" /> ИИ-наставник
              </h2>
              <p>Помогу разобраться в теме и подскажу следующий шаг.</p>
              <button className="ghost-input" onClick={() => onGo("mentor")}>
                Задать вопрос <Send size={17} aria-hidden="true" />
              </button>
            </section>
          )}
        </div>
      </div>
      <div className="bottom-grid">
        {path && next && (
          <section>
            <h2 className="block-title">
              <Play size={19} aria-hidden="true" /> Продолжить обучение
            </h2>
            <button className="continue" onClick={() => onOpenLesson(next)}>
              <span className="course-mark">
                <Code2 aria-hidden="true" />
              </span>
              <span>
                <strong>{path.title}</strong>
                <small>{next.title}</small>
                <span className="bar">
                  <i style={{ width: `${progress.percent}%` }} />
                </span>
              </span>
              <span className="play">
                <Play size={19} fill="currentColor" aria-hidden="true" />
              </span>
            </button>
          </section>
        )}
        <section>
          <div className="section-title">
            <h2 className="block-title">
              <Trophy size={19} aria-hidden="true" /> Открой новое
            </h2>
            <button className="subtle" onClick={() => onGo("courses")}>
              Все курсы
            </button>
          </div>
          <div className="mini-courses">
            {directions.map((direction) => {
              const group = courseGroups[direction.id];
              return (
                <button
                  key={direction.id}
                  onClick={() => group
                    ? onGo("courses")
                    : onChoose({ directionId: direction.id, topic: direction.title })}
                >
                  <DirectionIcon id={direction.id} />
                  <strong>{group?.title ?? direction.title}</strong>
                </button>
              );
            })}
          </div>
        </section>
      </div>
    </>
  );
}
