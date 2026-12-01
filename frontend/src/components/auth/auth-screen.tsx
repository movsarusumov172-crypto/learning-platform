"use client";

import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { authPost } from "@/lib/auth-api";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Eye,
  EyeOff,
  Mail,
} from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { Button, Notice } from "@/components/ui";
import { draftKey, readDraft } from "@/lib/onboarding";

type Screen = "login" | "register" | "verify";
type Providers = { google?: string; vk?: string };

const view = {
  register: {
    title: "Создать аккаунт",
    description: "Подтверди почту, чтобы создать аккаунт для своего обучения.",
    action: "Получить код",
  },
  login: {
    title: "Войти в аккаунт",
    description: "Введи почту и пароль, чтобы продолжить обучение.",
    action: "Войти",
  },
  verify: {
    title: "Подтвердить почту",
    description: "Введи адрес и шестизначный код из письма.",
    action: "Подтвердить код",
  },
};

const subscribeToHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

function hasReadyCourse() {
  try {
    const draft = readDraft(localStorage.getItem(draftKey));
    return Boolean(draft?.pathId && draft.courseReady);
  } catch {
    return false;
  }
}

export function AuthScreen({
  screen,
  providers,
}: {
  screen: Screen;
  providers: Providers;
}) {
  const hydrated = useSyncExternalStore(
    subscribeToHydration,
    clientSnapshot,
    serverSnapshot,
  );
  const [mascotPose, setMascotPose] = useState<"idle" | "cover" | "uncover">(
    "idle",
  );
  const [showPassword, setShowPassword] = useState(false);
  const [code, setCode] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const router = useRouter();
  const register = screen === "register";
  const verify = screen === "verify";
  const courseReady = hydrated && hasReadyCourse();
  const content = view[screen];

  return (
    <main id="main" className="shell auth-shell">
      <div className="auth-layout">
        <section className="auth-panel" aria-labelledby="auth-title">
          <Link
            className="auth-back"
            href={register || courseReady ? "/onboarding" : "/"}
          >
            <ArrowLeft size={17} />{" "}
            {register || courseReady ? "Мой маршрут" : "На главную"}
          </Link>
          <div className="auth-title">
            {verify ? (
              <span className="auth-title-icon" aria-hidden="true">
                <Mail size={23} />
              </span>
            ) : (
              <div
                className="auth-mascot"
                aria-hidden="true"
                data-pose={mascotPose}
                data-eyes={mascotPose === "cover" ? "closed" : "open"}
              >
                <span className="auth-mascot-sprite" />
              </div>
            )}
            <h1 id="auth-title">{content.title}</h1>
            <p className="auth-description">{content.description}</p>
            {register && (
              <p className="auth-switch">
                Уже есть аккаунт? <Link href="/auth/login">Войти</Link>
              </p>
            )}
          </div>

          {register && !courseReady ? (
            <div className="auth-survey-gate">
              {hydrated ? (
                <>
                  <p>Регистрация станет доступна после формирования курса.</p>
                  <Link href="/onboarding" className="button button-primary">
                    Перейти к маршруту <ArrowRight size={17} />
                  </Link>
                </>
              ) : (
                <p role="status">Открываем форму…</p>
              )}
            </div>
          ) : (
            <>
              <form
                className="auth-form"
                method="post"
                onSubmit={async (event) => {
                  event.preventDefault();
                  if (pending) return;
                  const data = new FormData(event.currentTarget);
                  const email = String(data.get("email") ?? "").trim();
                  const password = String(data.get("password") ?? "");
                  const confirmation = String(data.get("password_confirmation") ?? "");
                  const name = String(data.get("name") ?? "").trim();
                  if (register && (!name || password !== confirmation)) {
                    setNotice(!name ? "Введи имя." : "Пароли не совпадают.");
                    return;
                  }
                  setNotice("");
                  setPending(true);
                  try {
                    const ready = register
                      ? await authPost("register", { name, email, password, password_confirmation: confirmation })
                      : verify
                        ? await authPost("verify-email", { email, code })
                        : await authPost("login", { email, password, remember_me: data.get("remember_me") === "on" });
                    if (!ready) {
                      setNotice("Вход выполнен, но не удалось обновить защиту сессии. Обнови страницу перед продолжением.");
                      return;
                    }
                    router.push(register ? "/auth/verify" : verify ? "/onboarding" : "/");
                    router.refresh();
                  } catch (error) {
                    setNotice(error instanceof Error ? error.message : "Не удалось связаться с сервисом. Попробуй ещё раз.");
                  } finally {
                    setPending(false);
                  }
                }}
              >
                {register && <>
                  <label htmlFor="auth-name">Имя</label>
                  <input id="auth-name" name="name" className="text-input" autoComplete="name" maxLength={80} required />
                </>}
                <label htmlFor="auth-email">Электронная почта</label>
                <input
                  id="auth-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@example.com"
                  className="text-input"
                  required
                />
                {verify ? (
                  <>
                    <label htmlFor="auth-code">Код из письма</label>
                    <input
                      id="auth-code"
                      className="text-input auth-code"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      maxLength={6}
                      pattern="[0-9]{6}"
                      placeholder="000000"
                      value={code}
                      onChange={(event) =>
                        setCode(event.target.value.replace(/[^0-9]/g, ""))
                      }
                      required
                    />
                  </>
                ) : (
                  <>
                    <label htmlFor="auth-password">Пароль</label>
                    <div className="auth-password-wrap">
                      <input
                        id="auth-password"
                        name="password"
                        type={showPassword ? "text" : "password"}
                        autoComplete={
                          register ? "new-password" : "current-password"
                        }
                        minLength={register ? 12 : undefined}
                        maxLength={128}
                        placeholder={
                          register ? "От 12 до 128 символов" : "Введи пароль"
                        }
                        className="text-input"
                        onFocus={() => setMascotPose("cover")}
                        onBlur={() => setMascotPose("uncover")}
                        required
                      />
                      <button
                        className="auth-password-toggle"
                        type="button"
                        aria-label={
                          showPassword ? "Скрыть пароль" : "Показать пароль"
                        }
                        onClick={() => setShowPassword((value) => !value)}
                      >
                        {showPassword ? (
                          <EyeOff size={19} />
                        ) : (
                          <Eye size={19} />
                        )}
                      </button>
                    </div>
                    {register && <>
                      <label htmlFor="auth-password-confirmation">Повтори пароль</label>
                      <input id="auth-password-confirmation" name="password_confirmation" type={showPassword ? "text" : "password"} autoComplete="new-password" minLength={12} maxLength={128} className="text-input" onFocus={() => setMascotPose("cover")} onBlur={() => setMascotPose("uncover")} required />
                    </>}
                    {!register && <label className="auth-remember"><input type="checkbox" name="remember_me" /> Запомнить меня</label>}
                  </>
                )}
                <Button type="submit" disabled={pending}>
                  {pending ? "Подожди…" : content.action} <ArrowRight size={17} aria-hidden="true" />
                </Button>
              </form>

              {notice && <Notice tone="error" title={notice} />}
              {!verify && (
                <>
                  <div className="auth-divider">
                    <span>Или через аккаунт</span>
                  </div>
                  <div className="auth-providers">
                    <ProviderButton
                      label="VK ID"
                      href={providers.vk}
                      onUnavailable={() =>
                        setNotice("Вход через VK ID пока недоступен.")
                      }
                    />
                    <ProviderButton
                      label="Google"
                      href={providers.google}
                      onUnavailable={() =>
                        setNotice("Вход через Google пока недоступен.")
                      }
                    />
                  </div>
                </>
              )}

              {!register && (
                <div className="auth-switch auth-switch-bottom">
                  {verify ? (
                    <Link href="/auth/login">Вернуться ко входу</Link>
                  ) : courseReady ? (
                    <>
                      Нет аккаунта?{" "}
                      <Link href="/auth/register">Создать аккаунт</Link>
                    </>
                  ) : (
                    <Link href="/onboarding">Сформировать курс</Link>
                  )}
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </main>
  );
}

function ProviderButton({
  label,
  href,
  onUnavailable,
}: {
  label: "VK ID" | "Google";
  href?: string;
  onUnavailable: () => void;
}) {
  const content = (
    <>
      <span className="provider-mark">
        <Image
          src={label === "Google" ? "/auth-google.png" : "/auth-vk.svg"}
          alt=""
          width={26}
          height={26}
          unoptimized
        />
      </span>
      <span className="provider-label">
        <small>Продолжить через</small>
        <strong>{label}</strong>
      </span>
      <ArrowUpRight size={15} className="provider-arrow" aria-hidden="true" />
    </>
  );
  const accessibleName = `Продолжить через ${label}`;
  return href ? (
    <a href={href} className="provider-card" aria-label={accessibleName}>
      {content}
    </a>
  ) : (
    <button
      className="provider-card"
      type="button"
      aria-label={accessibleName}
      onClick={onUnavailable}
    >
      {content}
    </button>
  );
}
