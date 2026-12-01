let currentTopic: string | null = null;

// In-memory only: the current, unsaved onboarding choice is not persisted.
export function setMentorTopic(topic: string | null) { currentTopic = topic; }
export function getMentorTopic() { return currentTopic; }
