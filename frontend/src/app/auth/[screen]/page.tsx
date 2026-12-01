import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { AuthScreen } from "@/components/auth/auth-screen";

const screens = {
  login: "Вход",
  register: "Регистрация",
  verify: "Подтверждение почты",
};

type Screen = keyof typeof screens;
type PageProps = { params: Promise<{ screen: string }> };

function isScreen(value: string): value is Screen {
  return value === "login" || value === "register" || value === "verify";
}

function authEntry(value: string | undefined) {
  if (!value || /[\\\s]/.test(value)) return undefined;
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  try {
    const url = new URL(value);
    if (url.protocol === "https:" && !url.username && !url.password)
      return url.href;
  } catch {
    return undefined;
  }
}

export async function generateMetadata({
  params,
}: PageProps): Promise<Metadata> {
  const { screen } = await params;
  return isScreen(screen) ? { title: screens[screen] } : {};
}

export default async function AuthenticationPage({ params }: PageProps) {
  const { screen } = await params;
  if (!isScreen(screen)) notFound();

  const providers =
    screen === "register"
      ? {
          google: authEntry(process.env.AUTH_GOOGLE_REGISTER_URL),
          vk: authEntry(process.env.AUTH_VK_REGISTER_URL),
        }
      : {
          google: authEntry(process.env.AUTH_GOOGLE_LOGIN_URL),
          vk: authEntry(process.env.AUTH_VK_LOGIN_URL),
        };

  return <AuthScreen key={screen} screen={screen} providers={providers} />;
}
