import type { Metadata } from "next";
import { Search } from "lucide-react";
import { headers } from "next/headers";
import Link from "next/link";
import { api } from "../../lib/api";
import { CATEGORIES } from "../../lib/categories";
import { Empty, SpotCard } from "../../components/SpotCard";

export const metadata: Metadata = { title: "スポットを探す", robots: { index: false } };

export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; category?: string }>;
}) {
  const sp = await searchParams;
  const q = (sp.q ?? "").trim();
  const category = sp.category ?? "";
  const visitorIp = (await headers()).get("x-forwarded-for");
  const results = q ? await api.search(q, category, visitorIp) : null;
  const href = (c: string) => `/search?q=${encodeURIComponent(q)}${c ? `&category=${c}` : ""}`;

  return (
    <main>
      <h1>スポットを探す</h1>
      <form action="/search" method="get" role="search" className="search-box" style={{ marginBottom: "1.75rem" }}>
        <input name="q" type="search" defaultValue={q} placeholder="場所、温泉、紅葉など" aria-label="検索キーワード" />
        {category && <input type="hidden" name="category" value={category} />}
        <button type="submit" className="primary"><Search size={18} />検索</button>
      </form>

      {q && (
        <div className="tabs">
          {[["", "すべて"], ...Object.entries(CATEGORIES)].map(([c, label]) => (
            <Link key={c || "all"} href={href(c)} className={c === category ? "active" : ""}>{label}</Link>
          ))}
        </div>
      )}

      {!q && <p className="muted">キーワードを入力してください。誤字や一部の文字でも、近い名前・AIタグから関連度順に探します。</p>}
      {q && results === null && <p className="muted">検索に失敗しました。時間をおいて再度お試しください。</p>}
      {q && results && (
        <>
          <p className="small muted">「{q}」に近い順に {results.length} 件</p>
          <div className="grid">
            {results.map((s) => <SpotCard key={s.id} spot={s} level="h2" />)}
          </div>
          {results.length === 0 && <Empty kind="mountain" action={["/ranking", "ランキングから探す"]}>「{q}」に合う場所は見つかりませんでした。短い言葉や、別の言い方でもお試しください。</Empty>}
        </>
      )}
    </main>
  );
}
