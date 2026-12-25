import Link from "next/link";
import type { ReactNode } from "react";

const PAGES: [string, string][] = [
  ["/admin", "状況"],
  ["/admin/spots", "スポット"],
  ["/admin/events", "イベント"],
  ["/admin/drafts", "中国語の下書き"],
];

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <nav className="tabs" aria-label="管理メニュー">
        {PAGES.map(([href, label]) => <Link key={href} href={href} prefetch={false}>{label}</Link>)}
      </nav>
      {children}
    </>
  );
}
