"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Home, LogIn, Route, ChartNoAxesCombined } from "lucide-react";

const items = [
  { href: "/", label: "Главная", icon: Home },
  { href: "/onboarding", label: "Мой маршрут", icon: Route },
  { href: "/auth/login", label: "Войти", icon: LogIn },
];

export function Navigation() {
  const pathname = usePathname();
  const [authenticated, setAuthenticated] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/auth/me", { credentials: "include", cache: "no-store", signal: controller.signal })
      .then((response) => setAuthenticated(response.ok))
      .catch(() => { if (!controller.signal.aborted) setAuthenticated(false); });
    return () => controller.abort();
  }, [pathname]);
  const navigationItems = authenticated
    ? [...items.slice(0, 2), { href: "/account", label: "Мой прогресс", icon: ChartNoAxesCombined }]
    : items;

  return (
    <header className="site-header">
      <div className="shell header-inner">
        <Link href="/" className="brand" aria-label="Точка роста — на главную">
          <Image className="brand-avatar" src="/brand-avatar.jpg" alt="" width={44} height={44} priority />
          Точка<span>роста</span>
        </Link>
        <nav className="site-nav" aria-label="Основная навигация">
          {navigationItems.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={pathname === href ? "page" : undefined}
            >
              <Icon size={20} strokeWidth={1.8} />
              <span>{label}</span>
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
