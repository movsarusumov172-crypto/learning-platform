import { useState, type FormEvent } from "react";
import { login, register, verifyEmail } from "../api/auth";
import { errorText } from "../api/http";
import { ErrorBanner, PageHeader } from "../components/common";
import { GoogleAuthOption } from "../components/GoogleAuthOption";
import type { AuthMode } from "../navigation";

// The backend requires at least 12 characters for a new password.
const MIN_PASSWORD_LENGTH = 12;

type Mode = AuthMode | "verify";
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
type AuthProps = {
  authMode: AuthMode;
  onModeChange: (mode: AuthMode) => void;
  onSignedIn: () => void;
};

export function AuthScreen({ authMode, onModeChange, onSignedIn }: AuthProps) {
  const [email, setEmail] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const mode: Mode = email === null ? authMode : "verify";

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
      } else if (email !== null) {
        await verifyEmail(email, field("code"));
        onSignedIn();
      }
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  const text = email === null
    ? undefined
    : `Мы отправили код на ${email}. Введи его, чтобы создать аккаунт.`;
  return (
    <div className="account-auth">
      <PageHeader title={TITLES[mode]} text={text} />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      {mode !== "verify" && (
        <div className="account-auth-methods">
          <GoogleAuthOption mode={mode} />
          <p>Или используй почту</p>
        </div>
      )}
      <form key={mode} className="panel form-panel account-auth-form" onSubmit={(event) => void submit(event)}>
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
            onClick={() => onModeChange(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? "Создать аккаунт" : "Уже есть аккаунт? Войти"}
          </button>
        )}
      </form>
    </div>
  );
}
