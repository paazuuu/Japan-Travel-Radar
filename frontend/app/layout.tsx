import Link from "next/link";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { AccountSync, BottomNav, PwaRegister } from "../components/Pwa";

export const metadata: Metadata = {
  title: "Japan Travel AI Radar",
  description: "今行く価値のある場所を発見する旅行インテリジェンス基盤",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, statusBarStyle: "black-translucent", title: "Travel Radar" },
  icons: { icon: "/icon.svg", apple: "/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0b1120",
};

const links = [
  ["/", "🏠 Home"],
  ["/ranking", "📈 Ranking"],
  ["/search", "🔍 Search"],
  ["/map", "🗺 Map"],
  ["/food", "🍣 Food"],
  ["/events", "🎆 Events"],
  ["/planner", "🧳 Planner"],
  ["/saved", "⭐ Saved"],
  ["/login", "👤 Account"],
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ja">
      <body>
        <header className="nav">
          <div className="nav-inner">
            <Link href="/" className="brand">🧭 Travel Radar</Link>
            {links.map(([href, label]) => (
              <Link key={href} href={href} className="link">{label}</Link>
            ))}
            {/* A plain link: prefetching it would open the admin login dialog on every page. */}
            <a href="/admin" className="link">⚙ Admin</a>
          </div>
        </header>
        <div className="container">{children}</div>
        <BottomNav />
        <PwaRegister />
        <AccountSync />
      </body>
    </html>
  );
}
