"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, ArrowRight, Compass, X } from "lucide-react";

const directions = [
  { id: "programming", image: "guide-programming.png", title: "Программирование", question: "Создавай то, чего ещё нет", description: "Хочешь разрабатывать приложения, решать интересные задачи или работать в IT? Начни знакомство с программированием и узнай, как идеи превращаются в работающие проекты.", action: "Начать программировать" },
  { id: "english", image: "guide-english.png", title: "Английский язык", question: "Открой больше возможностей", description: "Путешествуй увереннее, общайся с людьми из разных стран и узнавай новое из первоисточников. Начни изучать английский в удобном темпе.", action: "Начать учить английский" },
  { id: "neural-networks", image: "guide-neural.png", title: "Работа с нейросетями", question: "Превращай идеи в результат", description: "Узнай, как использовать нейросети для творчества, работы и учёбы. Исследуй новые инструменты и находи практические решения для своих задач.", action: "Изучать нейросети" },
  { id: "exam-preparation", image: "guide-exam.png", title: "Подготовка к экзамену", question: "Подготовься с уверенностью", description: "Разберись, как организовать подготовку, повторять материал и справляться с заданиями. Двигайся к своей цели шаг за шагом.", action: "Начать подготовку" },
];

export function DirectionGuide() {
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const item = directions[index];
  return (
    <section className="guide-entry" aria-label="Помощь с выбором направления">
      <div><Compass size={23} aria-hidden="true" /><div><h2>Не знаешь, что выбрать?</h2><p>Познакомься с направлениями и найди то, что интересно именно тебе.</p></div></div>
      <button className="button button-secondary" onClick={() => setOpen(true)}>Не знаю, что выбрать <ArrowRight size={17} /></button>
      {open && <div className="guide-overlay" role="dialog" aria-modal="true" aria-labelledby="guide-title" onKeyDown={(event) => { if (event.key === "Escape") setOpen(false); }}>
        <div className="guide-card">
          <div className="guide-photo" style={{ backgroundImage: `url(/images/${item.image})` }} />
          <div className="guide-content">
            <button className="guide-close" onClick={() => setOpen(false)} aria-label="Закрыть презентацию"><X size={22} /></button>
            <p className="guide-category">{item.title}</p>
            <h2 id="guide-title">{item.question}</h2>
            <p className="guide-description">{item.description}</p>
            <Link className="button button-primary" href={{ pathname: "/onboarding", query: { direction: item.id } }}>{item.action} <ArrowRight size={17} /></Link>
            <div className="guide-controls">
              <button onClick={() => setIndex(index - 1)} disabled={index === 0} aria-label="Предыдущее направление"><ArrowLeft size={20} /></button>
              <span aria-live="polite">{index + 1} / {directions.length}</span>
              <button onClick={() => setIndex(index + 1)} disabled={index === directions.length - 1} aria-label="Следующее направление"><ArrowRight size={20} /></button>
            </div>
          </div>
        </div>
      </div>}
    </section>
  );
}
