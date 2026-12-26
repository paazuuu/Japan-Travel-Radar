"use client";

import { Bookmark, CircleUserRound, House, Map, Menu, Route, Search, Trophy, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "./Logo";

const MENU: [string, string][] = [
  ["/ranking", "ランキング"], ["/map", "地図"], ["/planner", "旅プラン"], ["/events", "イベント"], ["/food", "グルメ"],
];

const current = (path: string, href: string) =>
  (href === "/" ? path === "/" : path.startsWith(href)) ? ("page" as const) : undefined;

export function SiteHeader() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <Link href="/" className="brand"><Logo />Travel Radar</Link>
        <nav id="menu" className={open ? "menu open" : "menu"} aria-label="メインメニュー">
          {MENU.map(([href, label]) => <Link key={href} href={href} aria-current={current(path, href)}>{label}</Link>)}
        </nav>
        <div className="header-tools">
          <Link href="/search" className="icon-button" aria-label="検索" title="検索"><Search size={21} /></Link>
          <Link href="/saved" className="icon-button" aria-label="保存済み" title="保存済み"><Bookmark size={21} /></Link>
          <Link href="/login" className="icon-button" aria-label="アカウント" title="アカウント"><CircleUserRound size={21} /></Link>
          <button type="button" className="icon-button menu-toggle" aria-expanded={open} aria-controls="menu"
            aria-label={open ? "メニューを閉じる" : "メニューを開く"} onClick={() => setOpen(!open)}>
            {open ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </div>
    </header>
  );
}

const TABS = [["/", House, "ホーム"], ["/map", Map, "地図"], ["/ranking", Trophy, "ランキング"], ["/planner", Route, "旅プラン"], ["/saved", Bookmark, "保存"]] as const;

export function BottomNav() {
  const path = usePathname();
  return (
    <nav className="bottom-nav" aria-label="モバイルメニュー">
      {TABS.map(([href, Icon, label]) => (
        <Link key={href} href={href} aria-current={current(path, href)}><Icon size={22} strokeWidth={1.9} />{label}</Link>
      ))}
    </nav>
  );
}
