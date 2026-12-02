import { BarChart3, BookOpen, Flame, Trophy } from "lucide-react";

export function PageHeader({ title, text }: { title: string; text?: string }) {
  return (
    <header className="page-header">
      <h1>{title}</h1>
      {text && <p>{text}</p>}
    </header>
  );
}

export function Empty({
  text,
  action,
  onClick,
}: {
  text: string;
  action: string;
  onClick: () => void;
}) {
  return (
    <div className="empty">
      <p>{text}</p>
      <button className="outline" onClick={onClick}>
        {action}
      </button>
    </div>
  );
}

export function ErrorBanner({ text, onClose }: { text: string; onClose: () => void }) {
  return (
    <div role="alert" className="error">
      {text}
      <button onClick={onClose}>Закрыть</button>
    </div>
  );
}

type ProgressProps = {
  percent: number;
  done: number;
  level: number;
  achievements: number;
  onClick: () => void;
};

export function ProgressCard({ percent, done, level, achievements, onClick }: ProgressProps) {
  return (
    <section className="panel progress-card">
      <div className="section-title">
        <h2>
          <BarChart3 className="orange" size={18} aria-hidden="true" /> Твой прогресс
        </h2>
        <strong>{percent}%</strong>
      </div>
      <div className="bar">
        <i style={{ width: `${percent}%` }} />
      </div>
      <div className="progress-meta">
        <span>
          <BookOpen aria-hidden="true" /> <b>{done}</b>
          <small>уроков пройдено</small>
        </span>
        <span>
          <Flame aria-hidden="true" /> <b>{level}</b>
          <small>уровень</small>
        </span>
        <span>
          <Trophy aria-hidden="true" /> <b>{achievements}</b>
          <small>достижений</small>
        </span>
      </div>
      <button className="subtle" onClick={onClick}>
        Подробнее
      </button>
    </section>
  );
}
