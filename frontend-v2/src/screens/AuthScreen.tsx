import { useState, type FormEvent } from "react";
import { login, register, verifyEmail } from "../api/auth";
import { errorText } from "../api/http";
import { ErrorBanner, PageHeader } from "../components/common";

// The backend requires at least 12 characters for a new password.
const MIN_PASSWORD_LENGTH = 12;

type Mode = "login" | "register" | "verify";
const CODE_LENGTH = 6;

const TITLES: Record<Mode, string> = {
  login: "Вход",
  register: "Создать аккаунт",
  verify: "Подтверди почту",
};
const SUBMIT_LABELS: Record<Mode, string> = {
  login: "Войти",
  register: "Получить код",
  verify: "Подтвердить",
};

/** Login, registration and the e-mail code; guest progress joins the new account. */
export function AuthScreen({ onSignedIn }: { onSignedIn: () => void }) {
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const field = (name: string) => String(form.get(name) ?? "");
    setBusy(true);
    setError("");
    try {
      if (mode === "login") {
        await login(field("email"), field("password"));
        onSignedIn();
      } else if (mode === "register") {
        await register({
          name: field("name"),
          email: field("email"),
          password: field("password"),
          confirmation: field("confirmation"),
        });
        setEmail(field("email"));
        setMode("verify");
      } else {
        await verifyEmail(email, field("code"));
        onSignedIn();
      }
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  const text =
    mode === "verify"
      ? `Мы отправили код на ${email}. Введи его, чтобы создать аккаунт.`
      : "Аккаунт сохраняет прогресс и открывает его на любом устройстве.";
  return (
    <>
      <PageHeader title={TITLES[mode]} text={text} />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <form key={mode} className="panel form-panel" onSubmit={(event) => void submit(event)}>
        {mode === "register" && (
          <label>
            Имя
            <input name="name" required maxLength={80} autoComplete="name" />
          </label>
        )}
        {mode !== "verify" && (
          <label>
            Электронная почта
            <input type="email" name="email" required autoComplete="email" />
          </label>
        )}
        {mode !== "verify" && (
          <label>
            Пароль
            <input
              type="password"
              name="password"
              required
              minLength={mode === "register" ? MIN_PASSWORD_LENGTH : 1}
              maxLength={128}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
          </label>
        )}
        {mode === "register" && (
          <label>
            Пароль ещё раз
            <input
              type="password"
              name="confirmation"
              required
              minLength={MIN_PASSWORD_LENGTH}
              maxLength={128}
              autoComplete="new-password"
            />
          </label>
        )}
        {mode === "verify" && (
          <label>
            Код из письма
            <input
              name="code"
              required
              minLength={CODE_LENGTH}
              maxLength={CODE_LENGTH}
              inputMode="numeric"
              pattern="[0-9]{6}"
              autoComplete="one-time-code"
            />
          </label>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "Подождите…" : SUBMIT_LABELS[mode]}
        </button>
        {mode !== "verify" && (
          <button
            type="button"
            className="subtle"
            disabled={busy}
            onClick={() => setMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? "Создать аккаунт" : "Уже есть аккаунт? Войти"}
          </button>
        )}
      </form>
    </>
  );
}
