import Link from "next/link";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { BottomNav, SiteHeader } from "../components/Nav";
import { AccountSync, PwaRegister } from "../components/Pwa";

export const metadata: Metadata = {
  title: "Travel Radar — 関西の今、行く価値のある場所",
  description: "今行く価値のある場所を発見する旅行インテリジェンス基盤",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, statusBarStyle: "default", title: "Travel Radar" },
  icons: { icon: "/icon.svg", apple: "/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#ffffff",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ja">
      <body>
        <SiteHeader />
        <div className="container">{children}</div>
        <footer className="site-footer">
          <div className="site-footer-inner">
            <span>Travel Radar — 関西の旅先さがし</span>
            <Link href="/content">中国語コンテンツ</Link>
            {/* A plain link: prefetching it would open the admin login dialog on every page. */}
            <a href="/admin">管理</a>
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
          </div>
        </footer>
        <BottomNav />
        <PwaRegister />
        <AccountSync />
      </body>
    </html>
  );
}
