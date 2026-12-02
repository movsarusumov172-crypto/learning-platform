"use client";

import { useEffect, useRef, useState, type PointerEvent } from "react";
import { EyeOff, MessageCircle, Send, X } from "lucide-react";
import { askMentor } from "@/lib/mentor-api";

type Point = { x: number; y: number };

function usableBottom() {
  return window.innerWidth <= 760
    ? document.querySelector(".site-nav")?.getBoundingClientRect().top ?? window.innerHeight - 61
    : window.innerHeight;
}

function panelPosition(rect: DOMRect): Point {
  const margin = 12;
  const gap = 8;
  const width = Math.min(360, window.innerWidth - margin * 2);
  const bottom = usableBottom();
  const height = Math.min(390, bottom - margin * 2);
  const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(n, max));
  const y = clamp(rect.top + rect.height / 2 - height / 2, margin, bottom - height - margin);
  if (rect.left >= width + gap + margin) return { x: rect.left - width - gap, y };
  if (window.innerWidth - rect.right >= width + gap + margin) return { x: rect.right + gap, y };
  const x = clamp(rect.left + rect.width / 2 - width / 2, margin, window.innerWidth - width - margin);
  if (rect.top >= height + gap + margin) return { x, y: rect.top - height - gap };
  if (bottom - rect.bottom >= height + gap + margin) return { x, y: rect.bottom + gap };
  // On a very small screen prefer the side with more space; the panel stays inside the viewport.
  return { x, y: rect.top > bottom / 2 ? margin : bottom - height - margin };
}

export function SiteAssistant() {
  const [open, setOpen] = useState(false);
  const [moving, setMoving] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [menu, setMenu] = useState<Point | null>(null);
  const [position, setPosition] = useState<Point | null>(null);
  const [panel, setPanel] = useState<Point | null>(null);
  const [message, setMessage] = useState("");
  const [material, setMaterial] = useState<{ name: string; text: string } | null>(null);
  const [messages, setMessages] = useState<{ role: "user" | "assistant"; text: string }[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const sending = useRef(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const chat = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number; width: number; height: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);

  function updatePanel() {
    if (trigger.current) setPanel(panelPosition(trigger.current.getBoundingClientRect()));
  }
  useEffect(() => {
    function attach(event: Event) {
      const detail: unknown = (event as CustomEvent<unknown>).detail;
      if (!detail || typeof detail !== "object" || !("text" in detail) || !("name" in detail)) return;
      if (typeof detail.text !== "string" || typeof detail.name !== "string" || !detail.text.trim()) return;
      setMaterial({ name: detail.name, text: detail.text });
      setHidden(false);
      if (trigger.current) updatePanel();
      else {
        const width = window.innerWidth <= 600 ? 68 : 104;
        const height = window.innerWidth <= 600 ? 64 : 96;
        setPanel(panelPosition(new DOMRect(window.innerWidth - width - 12, usableBottom() - height - 12, width, height)));
      }
      setOpen(true);
    }
    window.addEventListener("mentor-attach-material", attach);
    return () => window.removeEventListener("mentor-attach-material", attach);
  }, []);
  useEffect(() => {
    function resize() {
      setPosition(null);
      setMenu(null);
      const small = window.innerWidth <= 600;
      const width = small ? 68 : 104;
      const height = small ? 64 : 96;
      const margin = small ? 8 : 12;
      setPanel(panelPosition(new DOMRect(window.innerWidth - width - margin, usableBottom() - height - margin, width, height)));
    }
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, []);
  useEffect(() => {
    if (chat.current) chat.current.scrollTop = chat.current.scrollHeight;
  }, [messages, pending, error, open]);
  useEffect(() => {
    if (!menu) return;
    function dismiss(event: globalThis.PointerEvent) {
      if (!menuRef.current?.contains(event.target as Node) && !trigger.current?.contains(event.target as Node)) setMenu(null);
    }
    function escape(event: KeyboardEvent) { if (event.key === "Escape") { setMenu(null); trigger.current?.focus(); } }
    window.addEventListener("pointerdown", dismiss);
    window.addEventListener("keydown", escape);
    menuRef.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => { window.removeEventListener("pointerdown", dismiss); window.removeEventListener("keydown", escape); };
  }, [menu]);
  function hideAssistant() { setOpen(false); setMenu(null); setHidden(true); setPosition(null); }
  function startDrag(event: PointerEvent<HTMLButtonElement>) {
    if (event.button !== 0) return;
    setMenu(null);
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
      const y = Math.max(0, Math.min(usableBottom() - d.height - 8, d.top + dy));
      setPosition({ x, y });
      if (open) setPanel(panelPosition(new DOMRect(x, y, d.width, d.height)));
    }
  }
  function endDrag() {
    setMoving(false);
    suppressClick.current = Boolean(drag.current?.moved);
    drag.current = null;
  }
  async function sendMessage() {
    const question = message.trim();
    if (!question || sending.current || material) return;
    sending.current = true;
    setPending(true);
    setError("");
    setMessage("");
    setMessages((items) => [...items, { role: "user", text: question }]);
    try {
      const answer = await askMentor(question);
      setMessages((items) => [...items, { role: "assistant", text: answer }]);
    } catch (err) {
      setMessages((items) => items.slice(0, -1));
      setMessage(question);
      setError(err instanceof Error ? err.message : "Не удалось отправить сообщение. Попробуй снова.");
    } finally {
      sending.current = false;
      setPending(false);
    }
  }
  function toggle() {
    if (suppressClick.current) { suppressClick.current = false; return; }
    updatePanel();
    setOpen((value) => !value);
  }
  return (
    <div className="site-assistant">
      {!hidden && open && panel && <section className="assistant-panel" aria-label="Чат с помощником" style={{ left: panel.x, top: panel.y, right: "auto", bottom: "auto" }}>
        <header className="assistant-header">
          <span className="assistant-avatar" aria-hidden="true" />
          <div><strong>Твой помощник</strong><span>Наставник по обучению</span></div>
          <button type="button" onClick={hideAssistant} aria-label="Скрыть наставника" title="Скрыть наставника"><EyeOff size={18} /></button>
          <button type="button" onClick={() => setOpen(false)} aria-label="Закрыть помощника"><X size={19} /></button>
        </header>
        <div ref={chat} className="assistant-chat" role="log" aria-label="Сообщения">
          <div className="assistant-chat-bubble">Привет! Я помогу тебе разобраться с платформой и учебной темой.</div>
          {messages.map((item, index) => <div key={index} className={`assistant-chat-bubble ${item.role === "user" ? "assistant-chat-user" : "assistant-chat-reply"}`}>{item.text}</div>)}
          {pending && <div className="assistant-thinking" role="status" aria-label="Ответ загружается"><span className="assistant-thinking-face" aria-hidden="true"><i /><i /><b /></span><span className="assistant-thinking-dots" aria-hidden="true"><i /><i /><i /></span></div>}
          {error && <p className="assistant-chat-error" role="alert">{error}</p>}
        </div>
        {material && <div className="assistant-material" role="status"><div><strong>Материал: {material.name}</strong><span>Текст будет передан наставнику вместе с вопросом, когда подключат обработку. Пока он остаётся в этой вкладке.</span></div><button type="button" onClick={() => setMaterial(null)} aria-label="Убрать материал"><X size={16} /></button></div>}
        <form className="assistant-composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(); }}>
          <label className="sr-only" htmlFor="assistant-message">Сообщение помощнику</label>
          <textarea id="assistant-message" value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Напиши сообщение…" rows={1} maxLength={2000} disabled={pending} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void sendMessage(); } }} />
          <button type="submit" disabled={pending || !message.trim() || Boolean(material)} aria-label="Отправить сообщение"><Send size={18} /></button>
        </form>
      </section>}
      {menu && !hidden && <div ref={menuRef} className="assistant-context-menu" role="menu" style={{ left: menu.x, top: menu.y }}><button type="button" role="menuitem" onClick={hideAssistant}><EyeOff size={16} /> Скрыть наставника</button></div>}
      {hidden ? <button type="button" className="assistant-restore" aria-label="Вернуть наставника" title="Вернуть наставника" onClick={() => setHidden(false)}><MessageCircle size={19} /></button> : <button ref={trigger} type="button" onContextMenu={(event) => { event.preventDefault(); setMoving(false); drag.current = null; setMenu({ x: Math.max(8, Math.min(event.clientX, window.innerWidth - 200)), y: Math.max(8, Math.min(event.clientY, window.innerHeight - 60)) }); }} className={`assistant-trigger ${open || moving ? "is-awake" : "is-sleeping"}`} style={position ? { left: position.x, top: position.y, right: "auto", bottom: "auto" } : undefined} onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={endDrag} onClick={toggle} aria-label={open ? "Закрыть помощника" : "Открыть помощника"} aria-expanded={open}>
        <span className="assistant-animal assistant-animal-sleep" aria-hidden="true" />
        <span className="assistant-animal assistant-animal-awake" aria-hidden="true" />
        {!open && !moving && <span className="assistant-sleep" aria-hidden="true"><i>z</i><i>z</i><i>z</i></span>}
      </button>}
    </div>
  );
}
