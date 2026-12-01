"use client";

import Link from "next/link";
import { ArrowLeft, FileText, Upload } from "lucide-react";
import { useState, type ChangeEvent } from "react";

export default function MaterialsPage() {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");

  async function loadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!/\.(txt|md)$/i.test(file.name)) { setError("Пока можно открыть только текстовые файлы .txt и .md."); return; }
    if (file.size > 1_000_000) { setError("Файл должен быть не больше 1 МБ."); return; }
    try {
      const content = await file.text();
      setText(content); setName(file.name); setError("");
    } catch { setError("Не удалось прочитать файл. Попробуй ещё раз."); }
  }
  return <main id="main" className="shell materials-shell">
    <Link href="/" className="text-link learning-back"><ArrowLeft size={17} /> На главную</Link>
    <div className="materials-heading"><span className="materials-heading-icon"><FileText size={23} /></span><div><p>Твоё пространство</p><h1>Свои материалы</h1><p>Собери заметки, с которыми хочешь работать.</p></div></div>
    <section className="materials-card" aria-labelledby="materials-editor-title">
      <div className="materials-card-head"><div><h2 id="materials-editor-title">Текст и конспекты</h2><p>Вставь текст или открой файл .txt / .md до 1 МБ.</p></div><label className="button button-secondary materials-upload"><Upload size={17} /> Открыть файл<input type="file" accept=".txt,.md,text/plain,text/markdown" onChange={loadFile} /></label></div>
      {name && <p className="materials-file">Открыт файл: <strong>{name}</strong></p>}
      {error && <p role="alert" className="materials-error">{error}</p>}
      <label className="sr-only" htmlFor="materials-text">Текст материала</label>
      <textarea id="materials-text" className="materials-editor" placeholder="Вставь конспект или напиши заметку…" value={text} onChange={(event) => setText(event.target.value)} />
      <div className="materials-foot"><span>Текст остаётся в этой вкладке и исчезнет после обновления страницы.</span><span>{text.length.toLocaleString("ru-RU")} символов</span></div>
    </section>
    <p className="materials-note">Создание уроков из материалов, презентаций и записей лекций появится после подключения обработки на сервере.</p>
  </main>;
}
