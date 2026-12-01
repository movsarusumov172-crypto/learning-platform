"use client";

import { useEffect, useRef, useState, type PointerEvent } from "react";
import { Send, X } from "lucide-react";

type Point = { x: number; y: number };

function panelPosition(rect: DOMRect): Point {
  const margin = 12;
  const gap = 8;
  const width = Math.min(360, window.innerWidth - margin * 2);
  const height = Math.min(390, window.innerHeight - margin * 2);
  const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(n, max));
  const y = clamp(rect.top + rect.height / 2 - height / 2, margin, window.innerHeight - height - margin);
  if (rect.left >= width + gap + margin) return { x: rect.left - width - gap, y };
  if (window.innerWidth - rect.right >= width + gap + margin) return { x: rect.right + gap, y };
  const x = clamp(rect.left + rect.width / 2 - width / 2, margin, window.innerWidth - width - margin);
  if (rect.top >= height + gap + margin) return { x, y: rect.top - height - gap };
  if (window.innerHeight - rect.bottom >= height + gap + margin) return { x, y: rect.bottom + gap };
  // On a very small screen prefer the side with more space; the panel stays inside the viewport.
  return { x, y: rect.top > window.innerHeight / 2 ? margin : window.innerHeight - height - margin };
}

export function SiteAssistant() {
  const [open, setOpen] = useState(false);
  const [moving, setMoving] = useState(false);
  const [position, setPosition] = useState<Point | null>(null);
  const [panel, setPanel] = useState<Point | null>(null);
  const [message, setMessage] = useState("");
  const trigger = useRef<HTMLButtonElement>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number; width: number; height: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);

  function updatePanel() {
    if (trigger.current) setPanel(panelPosition(trigger.current.getBoundingClientRect()));
  }
  useEffect(() => {
    window.addEventListener("resize", updatePanel);
    return () => window.removeEventListener("resize", updatePanel);
  }, []);
  function startDrag(event: PointerEvent<HTMLButtonElement>) {
    setMoving(true);
    const rect = event.currentTarget.getBoundingClientRect();
    drag.current = { x: event.clientX, y: event.clientY, left: rect.left, top: rect.top, width: rect.width, height: rect.height, moved: false };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function moveDrag(event: PointerEvent<HTMLButtonElement>) {
    if (!drag.current) return;
    const d = drag.current;
    const dx = event.clientX - d.x;
    const dy = event.clientY - d.y;
    if (Math.abs(dx) + Math.abs(dy) > 6) d.moved = true;
    if (d.moved) {
      const x = Math.max(0, Math.min(window.innerWidth - d.width, d.left + dx));
      const y = Math.max(0, Math.min(window.innerHeight - d.height, d.top + dy));
      setPosition({ x, y });
      if (open) setPanel(panelPosition(new DOMRect(x, y, d.width, d.height)));
    }
  }
  function endDrag() {
    setMoving(false);
    suppressClick.current = Boolean(drag.current?.moved);
    drag.current = null;
  }
  function toggle() {
    if (suppressClick.current) { suppressClick.current = false; return; }
    updatePanel();
    setOpen((value) => !value);
  }
  return (
    <div className="site-assistant">
      {open && panel && <section className="assistant-panel" aria-label="Чат с помощником" style={{ left: panel.x, top: panel.y, right: "auto", bottom: "auto" }}>
        <header className="assistant-header">
          <span className="assistant-avatar" aria-hidden="true" />
          <div><strong>Твой помощник</strong><span>Наставник по обучению</span></div>
          <button type="button" onClick={() => setOpen(false)} aria-label="Закрыть помощника"><X size={19} /></button>
        </header>
        <div className="assistant-chat" role="log" aria-label="Сообщения">
          <div className="assistant-chat-bubble">Привет! Я помогу тебе разобраться с платформой и учебной темой.</div>
          <p className="assistant-chat-status" role="status">Чат временно недоступен. Подключаем наставника.</p>
        </div>
        <form className="assistant-composer" onSubmit={(event) => event.preventDefault()}>
          <label className="sr-only" htmlFor="assistant-message">Сообщение помощнику</label>
          <textarea id="assistant-message" value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Напиши сообщение…" rows={1} maxLength={2000} />
          <button type="submit" disabled aria-label="Отправить сообщение" title="Чат пока недоступен"><Send size={18} /></button>
        </form>
      </section>}
      <button ref={trigger} type="button" className={`assistant-trigger ${open || moving ? "is-awake" : "is-sleeping"}`} style={position ? { left: position.x, top: position.y, right: "auto", bottom: "auto" } : undefined} onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag} onClick={toggle} aria-label={open ? "Закрыть помощника" : "Открыть помощника"} aria-expanded={open}>
        <span className="assistant-animal assistant-animal-sleep" aria-hidden="true" />
        <span className="assistant-animal assistant-animal-awake" aria-hidden="true" />
        {!open && !moving && <span className="assistant-sleep" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>}
      </button>
    </div>
  );
}
