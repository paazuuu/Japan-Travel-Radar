import Link from "next/link";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { BottomNav, SiteHeader } from "../components/Nav";
import { AccountSync, PwaRegister } from "../components/Pwa";

const NAME = "Travel Radar";
const DESCRIPTION = "関西の旅先を、話題と季節から選べます。料金・営業時間・行き方をまとめて確かめて、旅プランも作れます。";

export const metadata: Metadata = {
  // Shared links need a full address for their picture.
  metadataBase: new URL(process.env.FRONTEND_URL || "http://localhost:3000"),
  title: { default: `${NAME} — 関西の今、行く価値のある場所`, template: `%s — ${NAME}` },
  description: DESCRIPTION,
  openGraph: { siteName: NAME, locale: "ja_JP", type: "website", description: DESCRIPTION, images: [{ url: "/og.png", width: 1200, height: 630, alt: "湖に立つ鳥居の絵" }] },
  twitter: { card: "summary_large_image" },
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, statusBarStyle: "default", title: NAME },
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
        <div id="content" className="container" tabIndex={-1}>{children}</div>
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
