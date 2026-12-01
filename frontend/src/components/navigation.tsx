"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Home, LogIn, Route, TrendingUp } from "lucide-react";

const items = [
  { href: "/", label: "Главная", icon: Home },
  { href: "/onboarding", label: "Мой маршрут", icon: Route },
  { href: "/auth/login", label: "Войти", icon: LogIn },
];

export function Navigation() {
  const pathname = usePathname();

  return (
    <header className="site-header">
      <div className="shell header-inner">
        <Link href="/" className="brand" aria-label="Точка роста — на главную">
          <span className="brand-mark">
            <TrendingUp size={23} strokeWidth={2.25} />
          </span>
          Точка<span>роста</span>
        </Link>
        <nav className="site-nav" aria-label="Основная навигация">
          {items.map(({ href, label, icon: Icon }) => (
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
