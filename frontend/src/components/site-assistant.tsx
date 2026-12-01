"use client";

import { useRef, useState, type PointerEvent } from "react";
import { ArrowUpRight, X } from "lucide-react";

const help = [
  { question: "Как начать учиться?", answer: "На главной введи тему или выбери направление. Затем укажи уровень и цель — мы подготовим маршрут." },
  { question: "Где мой курс?", answer: "Открой «Мой маршрут» в меню. Там можно вернуться к сохранённому курсу и открыть следующий урок." },
  { question: "Когда нужна регистрация?", answer: "После пробного урока мы предложим создать аккаунт. Пока можно продолжать без регистрации." },
];

export function SiteAssistant() {
  const [open, setOpen] = useState(false);
  const [answer, setAnswer] = useState("");
  const [moving, setMoving] = useState(false);
  const [position, setPosition] = useState<{ x: number; y: number } | null>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);

  function startDrag(event: PointerEvent<HTMLButtonElement>) {
    setMoving(true);
    const rect = event.currentTarget.getBoundingClientRect();
    drag.current = { x: event.clientX, y: event.clientY, left: rect.left, top: rect.top, moved: false };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function moveDrag(event: PointerEvent<HTMLButtonElement>) {
    if (!drag.current) return;
    const dx = event.clientX - drag.current.x;
    const dy = event.clientY - drag.current.y;
    if (Math.abs(dx) + Math.abs(dy) > 6) drag.current.moved = true;
    if (drag.current.moved) setPosition({ x: Math.max(8, Math.min(window.innerWidth - 80, drag.current.left + dx)), y: Math.max(8, Math.min(window.innerHeight - 80, drag.current.top + dy)) });
  }
  function endDrag() {
    setMoving(false);
    suppressClick.current = Boolean(drag.current?.moved);
    drag.current = null;
  }
  return (
    <div className="site-assistant">
      {open && <section className="assistant-panel" aria-label="Помощник по сайту">
        <header className="assistant-header">
          <span className="assistant-avatar" aria-hidden="true" />
          <div><strong>Твой помощник</strong><span>Рядом, когда нужен совет</span></div>
          <button type="button" onClick={() => setOpen(false)} aria-label="Закрыть помощника"><X size={19} /></button>
        </header>
        <div className="assistant-content">
          <div className="assistant-greeting"><span>Привет!</span><p>Помогу освоиться и найти дорогу к знаниям.</p></div>
          <p className="assistant-prompt">С чего начнём?</p>
          <div className="assistant-questions">{help.map((item) => <button key={item.question} type="button" onClick={() => setAnswer(item.answer)}><span>{item.question}</span><ArrowUpRight size={16} aria-hidden="true" /></button>)}</div>
          {answer && <div className="assistant-answer" role="status"><strong>Подсказка</strong><p>{answer}</p></div>}
          <p className="assistant-note">Свободный чат появится после подключения ИИ-помощника.</p>
        </div>
      </section>}
      <button type="button" className={`assistant-trigger ${open || moving ? "is-awake" : "is-sleeping"}`} style={position ? { left: position.x, top: position.y, right: "auto", bottom: "auto" } : undefined} onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag} onClick={() => { if (suppressClick.current) { suppressClick.current = false; return; } setOpen((v) => !v); }} aria-label={open ? "Закрыть помощника" : "Открыть помощника"} aria-expanded={open}>
        <span className="assistant-animal" aria-hidden="true" />{!open && !moving && <span className="assistant-sleep" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>}
      </button>
    </div>
  );
}
