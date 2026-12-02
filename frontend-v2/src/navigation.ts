import { useCallback, useEffect, useState } from "react";

const PAGES = [
  "home", "courses", "map", "lesson", "history", "achievements", "mentor", "profile",
  "settings", "auth", "personalize",
] as const;
export type Page = typeof PAGES[number];
type Route = { page: Page; pathId: string | null; lessonId: string | null };

function readRoute(): Route {
  const query = new URLSearchParams(window.location.search);
  const page = PAGES.find((item) => item === query.get("page")) ?? "home";
  return { page, pathId: query.get("path"), lessonId: query.get("lesson") };
}

/** Course and lesson addresses survive reloads and participate in browser Back/Forward. */
export function useAppRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const onPopState = () => setRoute(readRoute());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const navigate = useCallback((next: Route) => {
    const query = new URLSearchParams();
    if (next.page !== "home") query.set("page", next.page);
    if (next.pathId) query.set("path", next.pathId);
    if (next.page === "lesson" && next.lessonId) query.set("lesson", next.lessonId);
    const search = query.size ? `?${query}` : window.location.pathname;
    window.history.pushState(null, "", search);
    setRoute(next);
    window.scrollTo(0, 0);
  }, []);

  return { route, navigate };
}
