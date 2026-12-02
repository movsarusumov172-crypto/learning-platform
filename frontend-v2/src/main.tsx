import "@xyflow/react/dist/style.css";
import "katex/dist/katex.min.css";
import "./style.css";
import {
  BookOpen,
  CalendarDays,
  ChevronLeft,
  Flame,
  Home,
  Map,
  Menu,
  Plus,
  Settings,
  Sparkles,
  Trophy,
  UserRound,
  X,
} from "lucide-react";
import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { errorText } from "./api/http";
import { getDirections } from "./api/learning";
import type { Direction, LearningPath, MapLesson } from "./api/types";
import { ErrorBanner } from "./components/common";
import { defaultPath, displayName, pathLessons, useLearner } from "./learner";
import {
  CoursesScreen,
  GeneratingScreen,
  PersonalizeScreen,
  type Draft,
} from "./screens/CourseScreens";
import { AuthScreen } from "./screens/AuthScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { LessonScreen } from "./screens/LessonScreen";
import { MentorScreen } from "./screens/MentorScreen";
import {
  AchievementsScreen,
  HistoryScreen,
  MapScreen,
  ProfileScreen,
} from "./screens/ProgressScreens";
import { SettingsScreen } from "./screens/SettingsScreen";

type Page =
  | "home"
  | "courses"
  | "map"
  | "lesson"
  | "history"
  | "achievements"
  | "mentor"
  | "profile"
  | "settings"
  | "auth"
  | "personalize"
  | "generating";

const MOBILE_MAX_WIDTH = 700;

const NAV: { id: Page; label: string; icon: typeof Home }[] = [
  { id: "home", label: "Главная", icon: Home },
  { id: "courses", label: "Курсы", icon: BookOpen },
  { id: "map", label: "Мой путь", icon: Map },
  { id: "history", label: "Занятия", icon: CalendarDays },
  { id: "achievements", label: "Достижения", icon: Trophy },
  { id: "mentor", label: "ИИ-наставник", icon: Sparkles },
  { id: "settings", label: "Настройки", icon: Settings },
];
const MOBILE_NAV: { id: Page; label: string; icon: typeof Home }[] = [
  { id: "home", label: "Главная", icon: Home },
  { id: "courses", label: "Курсы", icon: BookOpen },
  { id: "map", label: "Карта", icon: Map },
  { id: "history", label: "Занятия", icon: CalendarDays },
  { id: "profile", label: "Профиль", icon: UserRound },
];

function useMobile(): boolean {
  const [mobile, setMobile] = useState(() => window.innerWidth <= MOBILE_MAX_WIDTH);
  useEffect(() => {
    const update = () => setMobile(window.innerWidth <= MOBILE_MAX_WIDTH);
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return mobile;
}

function App() {
  const mobile = useMobile();
  const { learner, loadError, reload, setLearner } = useLearner();
  const [directions, setDirections] = useState<Direction[]>([]);
  const [page, setPage] = useState<Page>("home");
  const [menu, setMenu] = useState(false);
  const [error, setError] = useState("");
  const [currentPathId, setCurrentPathId] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>({ directionId: null, topic: "" });
  const [lesson, setLesson] = useState<MapLesson | null>(null);
  const [generating, setGenerating] = useState<LearningPath | null>(null);

  useEffect(() => {
    getDirections()
      .then(setDirections)
      .catch((cause: unknown) => setError(`Не удалось загрузить направления. ${errorText(cause)}`));
  }, []);

  const paths = learner?.paths ?? [];
  const path = paths.find((item) => item.id === currentPathId) ?? defaultPath(paths);

  const go = useCallback((next: Page) => {
    setPage(next);
    setMenu(false);
    window.scrollTo(0, 0);
  }, []);
  const choose = (next: Draft) => {
    setDraft(next);
    go("personalize");
  };
  const openLesson = (next: MapLesson) => {
    setLesson(next);
    go("lesson");
  };
  const openPath = async (next: LearningPath) => {
    setCurrentPathId(next.id);
    await reload();
    go("map");
  };
  const created = (next: LearningPath) => {
    setCurrentPathId(next.id);
    if (next.status === "generating") {
      setGenerating(next);
      go("generating");
      return;
    }
    void openPath(next);
  };
  const ready = useCallback(() => {
    setGenerating(null);
    void reload().then(() => go("map"));
  }, [reload, go]);
  const restart = async () => {
    setCurrentPathId(null);
    await reload();
    go("home");
  };

  if (!learner) {
    return (
      <div className="loading">
        {loadError ? (
          <ErrorBanner text={loadError} onClose={() => void reload()} />
        ) : (
          <>
            <div className="spinner" />
            <p>Загружаем твоё пространство…</p>
          </>
        )}
      </div>
    );
  }

  const lessons = path ? pathLessons(path) : [];
  const lessonIndex = lesson ? lessons.findIndex((item) => item.id === lesson.id) : -1;

  return (
    <div className={`app ${learner.preferences.reduce_motion ? "less-motion" : ""}`}>
      <aside className={`sidebar ${menu ? "shown" : ""}`}>
        <div className="brand">
          <Flame className="mark" size={22} aria-hidden="true" /> Точка роста{" "}
          <button
            className="icon close-menu"
            onClick={() => setMenu(false)}
            aria-label="Закрыть меню"
          >
            <X />
          </button>
        </div>
        <nav>
          {NAV.map(({ id, label, icon: Icon }) => (
            <button key={id} className={page === id ? "active" : ""} onClick={() => go(id)}>
              <Icon size={19} aria-hidden="true" />
              {label}
            </button>
          ))}
        </nav>
        <button className="new-topic" onClick={() => choose({ directionId: null, topic: "" })}>
          <Plus size={19} aria-hidden="true" /> Новая тема
        </button>
        <div className="streak">
          <Flame size={25} aria-hidden="true" />
          <div>
            Серия занятий<strong>{learner.gamification.current_streak} дн. подряд</strong>
          </div>
        </div>
      </aside>
      <div className="main-wrap">
        <header className="topbar">
          <button
            className="icon mobile-menu"
            onClick={() => setMenu(true)}
            aria-label="Открыть меню"
          >
            <Menu />
          </button>
          <button className="icon desktop-back" onClick={() => go("home")} aria-label="На главную">
            <ChevronLeft />
          </button>
          <div className="top-actions">
            <button className="profile-pill" onClick={() => go("profile")}>
              <span className="avatar">
                <UserRound size={20} aria-hidden="true" />
              </span>
              <span>
                {displayName(learner)}
                <small>{learner.account ? "Аккаунт" : "Гостевой режим"}</small>
              </span>
            </button>
          </div>
        </header>
        <main key={page} className="content">
          {error && <ErrorBanner text={error} onClose={() => setError("")} />}
          {page === "home" && (
            <HomeScreen
              learner={learner}
              path={path}
              directions={directions}
              mobile={mobile}
              onChoose={choose}
              onOpenLesson={openLesson}
              onGo={go}
            />
          )}
          {page === "courses" && (
            <CoursesScreen
              directions={directions}
              paths={paths}
              currentPathId={path?.id ?? null}
              onChoose={choose}
              onOpenPath={(next) => void openPath(next)}
            />
          )}
          {page === "personalize" && (
            <PersonalizeScreen draft={draft} directions={directions} onCreated={created} />
          )}
          {page === "generating" && generating && (
            <GeneratingScreen path={generating} onReady={ready} onBack={() => void restart()} />
          )}
          {page === "map" && (
            <MapScreen
              path={path}
              mobile={mobile}
              onOpenLesson={openLesson}
              onChooseCourse={() => go("courses")}
            />
          )}
          {page === "lesson" && path && lesson && (
            <LessonScreen
              key={lesson.id}
              path={path}
              lesson={lesson}
              position={`урок ${lessonIndex + 1} из ${lessons.length}`}
              onBack={() => go("map")}
              onCompleted={() => void reload()}
            />
          )}
          {page === "history" && <HistoryScreen onOpenMap={() => go("map")} />}
          {page === "achievements" && <AchievementsScreen learner={learner} />}
          {page === "mentor" && <MentorScreen path={path} />}
          {page === "profile" && (
            <ProfileScreen
              learner={learner}
              path={path}
              onAuth={() => go("auth")}
              onSettings={() => go("settings")}
              onOpenMap={() => go("map")}
            />
          )}
          {page === "settings" && (
            <SettingsScreen
              learner={learner}
              onChanged={setLearner}
              onSignedOut={() => void restart()}
            />
          )}
          {page === "auth" && (
            <AuthScreen onSignedIn={() => void reload().then(() => go("profile"))} />
          )}
        </main>
        <nav className="mobile-nav">
          {MOBILE_NAV.map(({ id, label, icon: Icon }) => (
            <button key={id} className={page === id ? "active" : ""} onClick={() => go(id)}>
              <Icon size={21} aria-hidden="true" />
              <span>{label}</span>
            </button>
          ))}
        </nav>
      </div>
    </div>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("The page has no #root element for the app");
createRoot(root).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
