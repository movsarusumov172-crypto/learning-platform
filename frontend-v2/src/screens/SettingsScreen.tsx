import { LogOut, Save } from "lucide-react";
import { useState } from "react";
import { logout, renameAccount } from "../api/auth";
import { errorText } from "../api/http";
import { savePreferences } from "../api/learning";
import type { Preferences } from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";
import { displayName, type Learner } from "../learner";

type SettingsProps = {
  learner: Learner;
  onChanged: (learner: Learner) => void;
  onSignedOut: () => void;
};

/** Settings are saved on the server, so they follow the learner to other devices. */
export function SettingsScreen({ learner, onChanged, onSignedOut }: SettingsProps) {
  const [name, setName] = useState(displayName(learner));
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  async function update(change: Partial<Preferences>) {
    setError("");
    try {
      const preferences = await savePreferences({ ...learner.preferences, ...change });
      onChanged({ ...learner, preferences });
    } catch (cause) {
      setError(`Настройка не сохранилась. ${errorText(cause)}`);
    }
  }

  async function saveName() {
    const clean = name.trim();
    if (!clean) return;
    setError("");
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
    }
  }

  async function signOut() {
    try {
      await logout();
      onSignedOut();
    } catch (cause) {
      setError(`Не удалось выйти. ${errorText(cause)}`);
    }
  }

  return (
    <>
      <PageHeader title="Настройки" text="Сделай обучение удобным для себя." />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="panel form-panel">
        <label>
          Имя профиля
          <input
            value={name}
            maxLength={80}
            onChange={(event) => {
              setName(event.target.value);
              setStatus("");
            }}
          />
        </label>
        <button className="outline" disabled={!name.trim()} onClick={() => void saveName()}>
          <Save size={17} aria-hidden="true" /> Сохранить имя
        </button>
        {status && <p role="status">{status}</p>}
        <label className="toggle">
          <span>
            Показывать наставника<small>Карточка на главной странице</small>
          </span>
          <input
            type="checkbox"
            checked={learner.preferences.show_mentor}
            onChange={(event) => void update({ show_mentor: event.target.checked })}
          />
        </label>
        <label className="toggle">
          <span>
            Анимации<small>Плавные переходы интерфейса</small>
          </span>
          <input
            type="checkbox"
            checked={!learner.preferences.reduce_motion}
            onChange={(event) => void update({ reduce_motion: !event.target.checked })}
          />
        </label>
        {learner.account && (
          <button className="outline" onClick={() => void signOut()}>
            <LogOut size={17} aria-hidden="true" /> Выйти
          </button>
        )}
      </section>
    </>
  );
}
