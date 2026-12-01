"use client";

import Link from "next/link";
import Image from "next/image";
import { ArrowLeft, FileText, Upload } from "lucide-react";
import { useEffect, useRef, useState, type ChangeEvent } from "react";

export default function MaterialsPage() {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [attachmentNote, setAttachmentNote] = useState("");
  const [photo, setPhoto] = useState<{ url: string; name: string; original: number; compressed: number } | null>(null);
  const [photoError, setPhotoError] = useState("");
  const [processing, setProcessing] = useState(false);
  const photoRequest = useRef(0);
  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo.url); }, [photo]);

  function askAboutMaterial() {
    if (!text.trim()) { setAttachmentNote("Сначала вставь текст или открой конспект."); return; }
    window.dispatchEvent(new CustomEvent("mentor-attach-material", { detail: { name: name || "Текст из заметки", text } }));
    setAttachmentNote("Текст подготовлен в чате. Отправка будет доступна после подключения обработки на сервере.");
  }
  async function loadPhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    const request = ++photoRequest.current;
    setPhotoError("");
    setProcessing(false);
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) { setPhotoError("Выбери фото в формате JPG, PNG или WebP."); return; }
    if (file.size > 15 * 1024 * 1024) { setPhotoError("Размер фото не должен превышать 15 МБ."); return; }
    setProcessing(true);
    try {
      const image = await createImageBitmap(file);
      try {
        const scale = Math.min(1, 2048 / Math.max(image.width, image.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(image.width * scale));
        canvas.height = Math.max(1, Math.round(image.height * scale));
        const context = canvas.getContext("2d");
        if (!context) throw new Error("canvas unavailable");
        context.drawImage(image, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/webp", 0.8));
        if (!blob || blob.type !== "image/webp") throw new Error("compression unavailable");
        if (request === photoRequest.current) setPhoto({ url: URL.createObjectURL(blob), name: file.name, original: file.size, compressed: blob.size });
      } finally { image.close(); }
    } catch { if (request === photoRequest.current) setPhotoError("Не удалось обработать фото. Попробуй другое изображение."); }
    finally { if (request === photoRequest.current) setProcessing(false); }
  }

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
      <button type="button" className="button button-secondary materials-ask" onClick={askAboutMaterial}>Спросить наставника по тексту</button>
      {attachmentNote && <p className="materials-feedback" role="status">{attachmentNote}</p>}
    </section>
    <section className="materials-card materials-photo" aria-labelledby="materials-photo-title">
      <div className="materials-card-head"><div><h2 id="materials-photo-title">Фото материала</h2><p>JPG, PNG или WebP до 15 МБ. Сожмём изображение в браузере.</p></div><label className="button button-secondary materials-upload"><Upload size={17} /> Выбрать фото<input aria-label="Выбрать фото материала" type="file" accept="image/jpeg,image/png,image/webp" onChange={loadPhoto} /></label></div>
      {processing && <p className="materials-feedback" role="status">Сжимаем фото…</p>}
      {photoError && <p className="materials-error" role="alert">{photoError}</p>}
      {photo && <div className="materials-photo-preview"><Image src={photo.url} width={280} height={180} unoptimized alt="Предпросмотр сжатого фото" /><div><strong>{photo.name}</strong><p>{(photo.original / 1024 / 1024).toFixed(2)} → {(photo.compressed / 1024 / 1024).toFixed(2)} МБ</p><button type="button" className="text-link" onClick={() => setPhoto(null)}>Убрать фото</button></div></div>}
      <p className="materials-note">Фото остаётся в этой вкладке. Сохранение и обработка на сервере пока не подключены.</p>
    </section>
    <p className="materials-note">Создание уроков из материалов, презентаций и записей лекций появится после подключения обработки на сервере.</p>
  </main>;
}
