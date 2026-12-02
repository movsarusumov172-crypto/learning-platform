import { Send } from "lucide-react";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { errorText } from "../api/http";
import { askMentor, getMentorMessages, type MentorContext } from "../api/learning";
import type { LearningPath, MentorMessage } from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";

const PAGE_LABELS: Record<string, string> = {
  home: "Главная", courses: "Курсы", map: "Карта знаний", lesson: "Урок",
  diagnostic: "Проверка знаний", personalize: "Настройка курса", history: "Занятия",
  achievements: "Достижения", profile: "Профиль", settings: "Настройки", auth: "Аккаунт",
};

/** Chat with the AI mentor; the conversation of each course is stored on the server. */
export function MentorScreen({ path, context, compact = false }: { path: LearningPath | null; context: MentorContext; compact?: boolean }) {
  const [messages, setMessages] = useState<MentorMessage[] | null>(null);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setMessages(null);
    setError("");
    getMentorMessages(path?.id ?? null)
      .then((history) => { if (!cancelled) setMessages(history); })
      .catch((cause: unknown) => {
        if (!cancelled) setError(`Не удалось загрузить переписку. ${errorText(cause)}`);
      });
    return () => { cancelled = true; };
  }, [path?.id]);

  async function send() {
    const text = question.trim();
    if (!text || sending || messages === null) return;
    setSending(true);
    setError("");
    try {
      const answer = await askMentor(text, context);
      const now = Math.floor(Date.now() / 1000);
      setMessages((current) => [
        ...(current ?? []),
        { role: "learner", text, created_at: now },
        { role: "mentor", text: answer, created_at: now },
      ]);
      setQuestion("");
    } catch (cause) {
      // The question stays in the field so it can be sent again.
      setError(errorText(cause));
    } finally {
      setSending(false);
    }
  }

  const pageLabel = PAGE_LABELS[context.page];
  return (
    <>
      {!compact && <PageHeader title="ИИ-наставник" text="Задай вопрос о своей теме и получи подсказку." />}
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="panel chat">
        {pageLabel && <p className="mentor-context">{pageLabel}{path ? ` · ${path.topic}` : ""}</p>}
        <div className="chat-messages" aria-live="polite">
          <div className="bubble ai">Спроси, что делать дальше, или попроси подсказку к заданию.</div>
          {messages === null && !error && <p role="status">Загружаем переписку…</p>}
          {messages?.map((message, index) => (
            <div key={index} className={`bubble ${message.role === "learner" ? "user" : "ai"}`}>
              {message.role === "mentor" ? (
                // The model answers in Markdown; raw HTML in it is not rendered.
                <div className="markdown">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.text}</ReactMarkdown>
                </div>
              ) : (
                message.text
              )}
            </div>
          ))}
          {sending && <div className="bubble ai">Думаю над ответом…</div>}
        </div>
        <form
          className="search"
          onSubmit={(event) => {
            event.preventDefault();
            void send();
          }}
        >
          <input
            aria-label="Сообщение наставнику"
            value={question}
            maxLength={2000}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Задай вопрос..."
          />
          <button
            aria-label="Отправить"
            disabled={!question.trim() || sending || messages === null}
          >
            <Send size={17} aria-hidden="true" />
          </button>
        </form>
      </section>
    </>
  );
}
