import type { Metadata } from "next";
import { CourseLessonPage } from "@/components/course/course-lesson";

export const metadata: Metadata = { title: "Урок" };

export default async function LessonPage({
  params,
}: {
  params: Promise<{ pathId: string; lessonId: string }>;
}) {
  const { pathId, lessonId } = await params;
  return (
    <CourseLessonPage
      key={JSON.stringify([pathId, lessonId])}
      pathId={pathId}
      lessonId={lessonId}
    />
  );
}
