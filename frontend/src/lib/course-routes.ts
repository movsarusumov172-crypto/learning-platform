export function courseUrl(pathId: string) {
  return `/courses/${encodeURIComponent(pathId)}`;
}

export function lessonUrl(pathId: string, lessonId: string) {
  return `${courseUrl(pathId)}/lessons/${encodeURIComponent(lessonId)}`;
}
