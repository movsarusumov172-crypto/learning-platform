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
import { getDirections, type MentorContext } from "./api/learning";
import type { Direction, LearningPath, MapLesson } from "./api/types";
import { ErrorBanner } from "./components/common";
import { CourseAccess } from "./components/CourseAccess";
import { defaultPath, displayName, pathLessons, useLearner } from "./learner";
import { useAppRoute, type AuthMode, type Page } from "./navigation";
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

const MOBILE_MAX_WIDTH = 700;
type MentorOrigin = { page: Page | "diagnostic"; pathId: string | null; lessonId: string | null };

function BrandName() {
  return (
    <span className="brand-name">
      <img className="brand-image" src="/tochka-rosta-mark.png" alt="" width="34" height="34" />
      <span>Точка роста</span>
    </span>
  );
}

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
  const { route, navigate } = useAppRoute();
  const { page, pathId: currentPathId } = route;
  const [menu, setMenu] = useState(false);
  const [mentorOpen, setMentorOpen] = useState(false);
  const [diagnosticPath, setDiagnosticPath] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState<Draft>({ directionId: null, topic: "" });
  const [mentorOrigin, setMentorOrigin] = useState<MentorOrigin | null>(() => {
    try {
      const stored: unknown = JSON.parse(sessionStorage.getItem("mentor-origin") ?? "null");
      if (stored && typeof stored === "object" && "page" in stored && typeof stored.page === "string" && "pathId" in stored && (stored.pathId === null || typeof stored.pathId === "string") && "lessonId" in stored && (stored.lessonId === null || typeof stored.lessonId === "string")) return stored as MentorOrigin;
    } catch { /* The chat remains available without saved navigation context. */ }
    return null;
  });

  useEffect(() => {
    getDirections()
      .then(setDirections)
      .catch((cause: unknown) => setError(`Не удалось загрузить направления. ${errorText(cause)}`));
  }, []);

  const paths = learner?.paths ?? [];
  const path = currentPathId
    ? paths.find((item) => item.id === currentPathId) ?? null
    : defaultPath(paths);
  const lessons = path ? pathLessons(path) : [];
  const lesson = lessons.find((item) => item.id === route.lessonId) ?? null;
  const visiblePage = path && diagnosticPath === path.id && (page === "map" || page === "lesson")
    ? "diagnostic" : page;

  const go = useCallback((next: Page, authMode?: AuthMode) => {
    if (next === "mentor" && route.page !== "mentor") {
      const origin: MentorOrigin = {
        page: visiblePage,
        pathId: path?.id ?? null,
        lessonId: visiblePage === "lesson" ? route.lessonId : null,
      };
      setMentorOrigin(origin);
      try { sessionStorage.setItem("mentor-origin", JSON.stringify(origin)); } catch { /* Navigation still works without storage. */ }
    }
    navigate({ ...route, page: next, pathId: path?.id ?? null, authMode });
    setMenu(false);
  }, [navigate, route, path?.id, visiblePage]);
  const choose = (next: Draft) => {
    setDraft(next);
    go("personalize");
  };
  const openLesson = (next: MapLesson) => {
    if (!path) return;
    navigate({ page: "lesson", pathId: path.id, lessonId: next.id });
    setMenu(false);
  };
  const openPath = async (next: LearningPath) => {
    await reload();
    navigate({ page: "map", pathId: next.id, lessonId: null });
  };
  const created = (next: LearningPath) => {
    void openPath(next);
  };
  const ready = useCallback(() => { void reload(); }, [reload]);
  const restart = async () => {
    setLearner(null);
    await reload();
    navigate({ page: "home", pathId: null, lessonId: null });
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

  const originPath = mentorOrigin?.pathId ? paths.find((item) => item.id === mentorOrigin.pathId) ?? null : null;
  const contextPath = originPath?.id === path?.id ? originPath : path;
  const mentorContext: MentorContext = {
    page: mentorOrigin?.page ?? "mentor",
    topic: contextPath?.topic ?? "",
    ...(contextPath ? { path_id: contextPath.id } : {}),
    ...(mentorOrigin?.page === "lesson" && originPath && originPath.id === contextPath?.id && pathLessons(originPath).some((item) => item.id === mentorOrigin.lessonId) && mentorOrigin.lessonId ? { lesson_id: mentorOrigin.lessonId } : {}),
  };
  const floatingContext: MentorContext = {
    page: visiblePage,
    topic: path?.topic ?? "",
    ...(path ? { path_id: path.id } : {}),
    ...(visiblePage === "lesson" && path && lesson ? { lesson_id: lesson.id } : {}),
  };
  const lessonIndex = lesson ? lessons.findIndex((item) => item.id === lesson.id) : -1;

  return (
    <div className={`app ${learner.preferences.reduce_motion ? "less-motion" : ""}`}>
      <aside className={`sidebar ${menu ? "shown" : ""}`}>
        <div className="brand">
          <BrandName />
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
          <div className="mobile-brand"><BrandName /></div>
          <button className="icon desktop-back" onClick={() => go("home")} aria-label="На главную">
            <ChevronLeft />
          </button>
          <div className="top-actions">
            <button
              className="profile-pill"
              aria-label="Открыть профиль"
              onClick={() => go("profile")}
            >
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
          {loadError && <ErrorBanner text={loadError} onClose={() => void reload()} />}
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
          {page === "map" && path?.status === "generating" && (
            <GeneratingScreen path={path} onReady={ready} onBack={() => go("courses")} />
          )}
          {page === "map" && path?.status === "failed" && (
            <>
              <p role="alert">Не получилось собрать этот курс. Выбери тему заново.</p>
              <button className="outline" onClick={() => go("courses")}>К выбору темы</button>
            </>
          )}
          {page === "map" && !path && (
            <MapScreen
              path={null}
              mobile={mobile}
              onOpenLesson={openLesson}
              onChooseCourse={() => go("courses")}
            />
          )}
          {page === "map" && path && ["active", "completed"].includes(path.status) && (
            <CourseAccess key={path.id} path={path} onPathChange={created} onDiagnosticView={setDiagnosticPath}>
              <MapScreen
                path={path}
                mobile={mobile}
                onOpenLesson={openLesson}
                onChooseCourse={() => go("courses")}
              />
            </CourseAccess>
          )}
          {page === "lesson" && path && lesson && (
            <CourseAccess key={path.id} path={path} onPathChange={created} onDiagnosticView={setDiagnosticPath}>
              <LessonScreen
                key={lesson.id}
                path={path}
                lesson={lesson}
                position={`урок ${lessonIndex + 1} из ${lessons.length}`}
                onBack={() => go("map")}
                onCompleted={() => void reload()}
              />
            </CourseAccess>
          )}
          {page === "lesson" && (!path || !lesson) && (
            <p role="alert">Урок не найден. Открой курс из списка «Курсы».</p>
          )}
          {page === "history" && <HistoryScreen onOpenMap={() => go("map")} />}
          {page === "achievements" && <AchievementsScreen learner={learner} />}
          {page === "mentor" && <MentorScreen path={contextPath} context={mentorContext} />}
          {page === "profile" && (
            <ProfileScreen
              learner={learner}
              path={path}
              onAuth={() => go("auth")}
              onSettings={() => go("settings")}
              onAchievements={() => go("achievements")}
              onOpenMap={() => go("map")}
            />
          )}
          {page === "settings" && (
            <SettingsScreen
              learner={learner}
              onChanged={setLearner}
              onAuth={(mode) => go("auth", mode)}
              onSignedOut={() => void restart()}
            />
          )}
          {page === "auth" && (
            <AuthScreen
              key={route.authMode ?? "login"}
              authMode={route.authMode ?? "login"}
              onModeChange={(mode) => go("auth", mode)}
              onSignedIn={() => void reload().then(() => go("profile"))}
            />
          )}
        </main>
        {learner.preferences.show_mentor && page !== "mentor" && (
          <div className="floating-mentor">
            {mentorOpen && <section className="floating-mentor-panel" aria-label="Чат с наставником">
              <header><strong>ИИ-наставник</strong><button type="button" className="icon" onClick={() => setMentorOpen(false)} aria-label="Закрыть наставника"><X size={18} /></button></header>
              <MentorScreen path={path} context={floatingContext} compact />
            </section>}
            <button type="button" className="floating-mentor-trigger" onClick={() => setMentorOpen((value) => !value)} aria-label={mentorOpen ? "Закрыть наставника" : "Открыть наставника"} aria-expanded={mentorOpen}>
              <img src={mentorOpen ? "/mentor-awake.webp" : "/mentor-sleep.webp"} alt="" />
            </button>
          </div>
        )}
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
const appRoot = createRoot(root);
appRoot.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

if (import.meta.hot) import.meta.hot.dispose(() => appRoot.unmount());
