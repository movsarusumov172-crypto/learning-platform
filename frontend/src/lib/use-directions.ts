"use client";

import { useEffect, useState } from "react";
import { getDirections, type Direction } from "./learning-api";

type Catalog =
  | { kind: "loading" }
  | { kind: "ready"; directions: Direction[] }
  | { kind: "error" };

export function useDirections() {
  const [catalog, setCatalog] = useState<Catalog>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    getDirections(request.signal)
      .then((directions) => {
        if (!request.signal.aborted) setCatalog({ kind: "ready", directions });
      })
      .catch(() => {
        if (!request.signal.aborted) setCatalog({ kind: "error" });
      });
    return () => request.abort();
  }, [attempt]);

  return {
    catalog,
    reload() {
      setCatalog({ kind: "loading" });
      setAttempt((value) => value + 1);
    },
  };
}
