import { Suspense } from "react";
import type { Metadata } from "next";
import { Onboarding } from "@/components/onboarding/onboarding";

export const metadata: Metadata = { title: "Твой маршрут" };
export default function OnboardingPage() {
  return (
    <main id="main" className="shell onboarding-shell">
      <Suspense fallback={<p role="status">Готовим первые шаги…</p>}>
        <Onboarding />
      </Suspense>
    </main>
  );
}
