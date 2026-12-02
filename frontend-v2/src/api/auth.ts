import { ApiError, api } from "./http";
import type { Account } from "./types";

/** The signed-in account, or null for a guest or a server without accounts. */
export async function getAccount(): Promise<Account | null> {
  try {
    return await api<Account>("/auth/me");
  } catch (error) {
    const guest =
      error instanceof ApiError &&
      (error.code === "account_session_required" || error.code === "auth_unavailable");
    if (guest) return null;
    throw error;
  }
}

export function login(email: string, password: string): Promise<Account> {
  return api("/auth/login", {
    method: "POST",
    body: { email, password, remember_me: true },
  });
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

export function verifyEmail(email: string, code: string): Promise<Account> {
  return api("/auth/verify-email", { method: "POST", body: { email, code } });
}

export async function logout(): Promise<void> {
  await api("/auth/logout", { method: "POST" });
}

export function renameAccount(name: string): Promise<Account> {
  return api("/auth/me", { method: "PATCH", body: { name } });
}
