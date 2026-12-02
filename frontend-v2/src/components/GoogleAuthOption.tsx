import type { AuthMode } from "../navigation";

function googleEntry(mode: AuthMode): string | null {
  const login = import.meta.env.VITE_GOOGLE_LOGIN_URL;
  const register = import.meta.env.VITE_GOOGLE_REGISTER_URL;
  const value = (mode === "register" ? register || login : login)?.trim();
  if (!value) return null;
  try {
    const url = new URL(value, window.location.origin);
    if (value.startsWith("/")) return url.origin === window.location.origin ? url.href : null;
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

export function GoogleAuthOption({ mode }: { mode: AuthMode }) {
  const url = googleEntry(mode);
  const label = mode === "register" ? "Регистрация через Google" : "Войти через Google";
  const content = <><img src="/auth-google.png" alt="" width="18" height="18" />{label}</>;

  if (url) return <a className="outline account-google" href={url}>{content}</a>;
  return (
    <div className="account-google-option">
      <button className="outline account-google" type="button" disabled>{content}</button>
      <small>Вход через Google пока недоступен.</small>
    </div>
  );
}
