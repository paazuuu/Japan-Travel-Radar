import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Empty } from "../../components/Place";
import { api } from "../../lib/api";
import { GUIDES } from "../../lib/guides";

export const metadata: Metadata = {
  title: "体験・見どころ", description: "外国文化の町、歴史、体験、陶芸、キャンプ、スキーやプール。関西でできることから行き先を探せます。",
};

export default async function GuidesPage() {
  await connection();
  const themes = await api.guideThemes();
  const count = (theme: string) => themes?.find((t) => t.value === theme)?.count ?? 0;
  const shown = GUIDES.filter((g) => count(g.theme));
  return (
    <main>
      <h1>体験・見どころ</h1>
      {shown.length > 0
        ? <ul className="list">{shown.map((g) => (
            <li key={g.theme}>
              <Link href={`/guides/${g.theme}`} className="guide-row">
                <h2 className="name">{g.title}</h2><span className="place-facts"><b>{count(g.theme)}か所</b></span>
                <p className="place-text">{g.about}</p>
              </Link>
            </li>
          ))}</ul>
        : <Empty action={["/ranking", "ランキングを見る"]}>{themes ? "場所の情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>}
    </main>
  );
}
