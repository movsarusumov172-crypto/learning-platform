import type { Metadata, Viewport } from "next";
import "@fontsource-variable/manrope";
import "./globals.css";

export const metadata: Metadata = {
  title: "Точка роста — презентация",
  description: "Интерактивная презентация персональной учебной платформы «Точка роста».",
  icons: { icon: "/brand/icon.svg" },
};

export const viewport: Viewport = {
  themeColor: "#090a0d",
  colorScheme: "dark",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ru">
      <body>{children}</body>
    </html>
  );
}
