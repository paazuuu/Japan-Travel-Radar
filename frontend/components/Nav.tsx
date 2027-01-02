"use client";

import { Bookmark, CircleUserRound, House, Map, Menu, Route, Search, Trophy, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Logo } from "./Logo";

const MENU: [string, string][] = [
  ["/ranking", "ランキング"], ["/map", "地図"], ["/planner", "旅プラン"], ["/events", "イベント"], ["/food", "グルメ"], ["/guides", "体験・見どころ"], ["/rides", "自転車"],
];

const current = (path: string, href: string) =>
  (href === "/" ? path === "/" : path.startsWith(href)) ? ("page" as const) : undefined;

export function SiteHeader() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => setOpen(false), [path]);
  function closeOnEscape(e: React.KeyboardEvent) {
    if (e.key !== "Escape" || !open) return;
    setOpen(false);
    toggle.current?.focus();
  }
  return (
    <header className="site-header" onKeyDown={closeOnEscape}>
      <a href="#content" className="skip">本文へ移動</a>
      <div className="site-header-inner">
        <Link href="/" className="brand"><Logo /><span>Travel Radar</span></Link>
        <nav id="menu" className={open ? "menu open" : "menu"} aria-label="メインメニュー">
          {MENU.map(([href, label]) => <Link key={href} href={href} aria-current={current(path, href)}>{label}</Link>)}
        </nav>
        <div className="header-tools">
          <Link href="/search" aria-current={current(path, "/search")}><Search size={24} aria-hidden="true" /><span>検索</span></Link>
          <Link href="/saved" className="in-bottom-nav" aria-current={current(path, "/saved")}><Bookmark size={24} aria-hidden="true" /><span>保存</span></Link>
          <Link href="/login" aria-current={current(path, "/login")}><CircleUserRound size={24} aria-hidden="true" /><span>ログイン</span></Link>
          <button ref={toggle} type="button" className="menu-toggle" aria-expanded={open} aria-controls="menu"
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
        <Link key={href} href={href} aria-current={current(path, href)}><Icon size={22} strokeWidth={2} />{label}</Link>
      ))}
    </nav>
  );
}
