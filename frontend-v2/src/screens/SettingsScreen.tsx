import { LogOut, Mail, UserRound } from "lucide-react";
import { useState } from "react";
import { logout, renameAccount } from "../api/auth";
import { errorText } from "../api/http";
import { savePreferences } from "../api/learning";
import type { Preferences } from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";
import { displayName, type Learner } from "../learner";
import type { AuthMode } from "../navigation";

type SettingsProps = {
  learner: Learner;
  onChanged: (learner: Learner) => void;
  onAuth: (mode: AuthMode) => void;
  onSignedOut: () => void;
};

/** Settings are saved on the server, so they follow the learner to other devices. */
export function SettingsScreen({ learner, onChanged, onAuth, onSignedOut }: SettingsProps) {
  const [name, setName] = useState(displayName(learner));
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function update(change: Partial<Preferences>) {
    setBusy(true);
    setError("");
    try {
      const preferences = await savePreferences({ ...learner.preferences, ...change });
      onChanged({ ...learner, preferences });
    } catch (cause) {
      setError(`Настройка не сохранилась. ${errorText(cause)}`);
    } finally {
      setBusy(false);
    }
  }

  async function saveName() {
    const clean = name.trim();
    if (!clean) return;
    setError("");
    setBusy(true);
    try {
      if (learner.account) {
        const account = await renameAccount(clean);
        onChanged({ ...learner, account });
      } else {
        const preferences = await savePreferences({ ...learner.preferences, display_name: clean });
        onChanged({ ...learner, preferences });
      }
      setStatus("Имя сохранено.");
    } catch (cause) {
      setError(`Имя не сохранилось. ${errorText(cause)}`);
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    try {
      await logout();
      onSignedOut();
    } catch (cause) {
      setError(`Не удалось выйти. ${errorText(cause)}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="settings-page">
      <PageHeader title="Настройки" />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="settings-section" aria-labelledby="account-settings">
        <h2 id="account-settings">Аккаунт</h2>
        <div className="settings-identity">
          <span className="avatar"><UserRound size={18} aria-hidden="true" /></span>
          <span>
            <strong>{displayName(learner)}</strong>
            <small>{learner.account?.email ?? "Гостевой режим"}</small>
          </span>
        </div>
        <form
          className="settings-name"
          onSubmit={(event) => {
            event.preventDefault();
            void saveName();
          }}
        >
          <label>
            Имя профиля
            <input
              autoComplete="name"
              value={name}
              maxLength={80}
              disabled={busy}
              onChange={(event) => {
                setName(event.target.value);
                setStatus("");
              }}
            />
          </label>
          <button className="outline" disabled={!name.trim() || name.trim() === displayName(learner) || busy}>
            Сохранить имя
          </button>
          {status && <p role="status">{status}</p>}
        </form>
        {!learner.account && (
          <div className="settings-actions">
            <button className="primary account-primary" onClick={() => onAuth("login")}>
              <Mail size={17} aria-hidden="true" /> Войти
            </button>
            <button className="outline" onClick={() => onAuth("register")}>Создать аккаунт</button>
          </div>
        )}
      </section>
      <section className="settings-section settings-preferences" aria-labelledby="interface-settings">
        <h2 id="interface-settings">Интерфейс</h2>
        <label className="settings-toggle">
          <span>ИИ-наставник<small>Показывать быстрый доступ к чату</small></span>
          <input type="checkbox" role="switch" disabled={busy} checked={learner.preferences.show_mentor}
            onChange={(event) => void update({ show_mentor: event.target.checked })} />
        </label>
        <label className="settings-toggle">
          <span>Анимации<small>Плавные переходы между экранами</small></span>
          <input type="checkbox" role="switch" disabled={busy} checked={!learner.preferences.reduce_motion}
            onChange={(event) => void update({ reduce_motion: !event.target.checked })} />
        </label>
      </section>
      {learner.account && (
        <div className="settings-signout">
          <button className="outline" disabled={busy} onClick={() => void signOut()}>
            <LogOut size={17} aria-hidden="true" /> Выйти из аккаунта
          </button>
        </div>
      )}
    </div>
  );
}
