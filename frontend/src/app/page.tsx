import Form from "next/form";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { DirectionGuide } from "@/components/course/direction-guide";
import { DirectionCatalog } from "@/components/course/direction-catalog";
import { HeroMotion } from "@/components/course/hero-motion";
import { maxTopicLength } from "@/lib/onboarding";

export default function Home() {
  return (
    <main id="main" className="shell home-shell">
      <section className="hero" aria-labelledby="home-title">
        <div className="hero-copy">
          <div className="hero-intro">
            <span /> Обучение в твоём темпе
          </div>
          <h1 id="home-title">
            Знания начинаются с <span>интереса.</span>
          </h1>
          <p>
            Расскажи, чему хочешь научиться. Мы поможем определить цель и начать
            с подходящего урока.
          </p>
          <Form action="/onboarding" className="topic-form">
            <input type="hidden" name="direction" value="custom" />
            <label htmlFor="start-topic">Что хочешь изучить?</label>
            <div className="topic-form-controls">
              <input
                id="start-topic"
                name="topic"
                type="text"
                placeholder="Например, Python"
                maxLength={maxTopicLength}
                pattern={String.raw`.*\S.*`}
                title="Введи тему обучения"
                autoComplete="off"
                required
              />
              <button type="submit" className="button button-primary">
                Начать <ArrowRight size={18} />
              </button>
            </div>
          </Form>
        </div>

        <HeroMotion />
      </section>

      <DirectionGuide />
      <DirectionCatalog />
      <section className="materials-entry" aria-labelledby="materials-entry-title">
        <div><h2 id="materials-entry-title">Свои материалы</h2><p>Открой текстовый конспект или добавь заметку для обучения.</p></div>
        <Link href="/materials" className="button button-secondary">Открыть материалы <ArrowRight size={17} /></Link>
      </section>
    </main>
  );
}
