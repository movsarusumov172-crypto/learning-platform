import { ApiError, api } from "./http";
import type { Account } from "./types";
import { checked, isAccount } from "./validation";

/** The signed-in account, or null for a guest or a server without accounts. */
export async function getAccount(): Promise<Account | null> {
  try {
    return checked(await api<unknown>("/auth/me"), isAccount, "профиль");
  } catch (error) {
    const guest =
      error instanceof ApiError &&
      (error.code === "account_session_required" || error.code === "auth_unavailable");
    if (guest) return null;
    throw error;
  }
}

export async function login(email: string, password: string): Promise<Account> {
  const account = await api<unknown>("/auth/login", {
    method: "POST",
    body: { email, password, remember_me: true },
  });
  return checked(account, isAccount, "профиль");
}

export type Registration = { name: string; email: string; password: string; confirmation: string };

/** Sends the confirmation code; the account exists after verifyEmail. */
export async function register(registration: Registration): Promise<void> {
  await api("/auth/register", {
    method: "POST",
    body: {
      name: registration.name,
      email: registration.email,
      password: registration.password,
      password_confirmation: registration.confirmation,
    },
  });
}

export async function verifyEmail(email: string, code: string): Promise<Account> {
  const account = await api<unknown>("/auth/verify-email", {
    method: "POST", body: { email, code },
  });
  return checked(account, isAccount, "профиль");
}

export async function logout(): Promise<void> {
  await api("/auth/logout", { method: "POST" });
}

export async function renameAccount(name: string): Promise<Account> {
  const account = await api<unknown>("/auth/me", { method: "PATCH", body: { name } });
  return checked(account, isAccount, "профиль");
}
