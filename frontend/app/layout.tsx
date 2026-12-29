import Link from "next/link";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@fontsource/biz-udpgothic/400.css";
import "@fontsource/biz-udpgothic/700.css";
import "./globals.css";
import { BottomNav, SiteHeader } from "../components/Nav";
import { AccountSync, PwaRegister } from "../components/Pwa";

const NAME = "Travel Radar";
const DESCRIPTION = "関西の旅先を、話題と季節の点数で毎日並べています。料金・営業時間・行き方を調べて、旅プランも作れます。";

export const metadata: Metadata = {
  // Shared links need a full address for their picture.
  metadataBase: new URL(process.env.FRONTEND_URL || "http://localhost:3000"),
  title: { default: `${NAME}｜関西の旅先と旅プラン`, template: `%s｜${NAME}` },
  description: DESCRIPTION,
  openGraph: { siteName: NAME, locale: "ja_JP", type: "website", description: DESCRIPTION, images: [{ url: "/og.png", width: 1200, height: 630, alt: "府県ごとに色分けした関西の地図" }] },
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
                        <Link href="/content">中国語コンテンツ</Link>
            {/* A plain link: prefetching it would open the admin login dialog on every page. */}
            <a href="/admin">管理</a>
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
            <span>府県の形: 国土地理院「地球地図日本」を加工</span>
          </div>
        </footer>
        <BottomNav />
        <PwaRegister />
        <AccountSync />
      </body>
    </html>
  );
}
