import type { Metadata } from "next";
import { CourseMap } from "@/components/course/course-map";

export const metadata: Metadata = { title: "Карта курса" };

export default async function CoursePage({
  params,
}: {
  params: Promise<{ pathId: string }>;
}) {
  const { pathId } = await params;
  return <CourseMap key={pathId} pathId={pathId} />;
}
