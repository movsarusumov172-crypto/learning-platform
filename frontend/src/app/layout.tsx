import type { Metadata, Viewport } from "next";
import { Navigation } from "@/components/navigation";
import { SiteAssistant } from "@/components/site-assistant";
import "@fontsource-variable/manrope";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Точка роста — персональное обучение",
    template: "%s · Точка роста",
  },
  description: "Выбери тему, поставь цель и учись в своём темпе.",
  icons: { icon: "/brand-avatar.jpg", apple: "/brand-avatar.jpg" },
};

export const viewport: Viewport = {
  themeColor: "#f4f5fa",
  viewportFit: "cover",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ru">
      <head>
        <link rel="preload" href="/assistant-sleep.webp" as="image" />
        <link rel="preload" href="/assistant-awake.webp" as="image" />
      </head>
      <body>
        <a className="skip-link" href="#main">
          Перейти к содержимому
        </a>
        <Navigation />
        {children}
        <SiteAssistant />
        <footer className="site-footer shell">
          <strong>Точка роста</strong>
          <span>Персональная учебная платформа</span>
        </footer>
      </body>
    </html>
  );
}
