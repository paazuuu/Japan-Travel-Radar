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
          ))}
            <li key="learn">
              <Link href="/learn" className="guide-row">
                <h2 className="name">勉強になる場所</h2>
                <p className="place-text">歴史や世界の中での意味、学校で習う内容とのつながり、その場所のよさ。時代や興味から選べます。</p>
              </Link>
            </li>
            <li key="rides">
              <Link href="/rides" className="guide-row">
                <h2 className="name">自転車で旅する</h2>
                <p className="place-text">琵琶湖や淡路島の一周、川ぞい、峠ごえ。地図、距離、登り、道中の見どころと、自転車でこそ行きたい景色です。</p>
              </Link>
            </li>
          </ul>
        : <Empty action={["/ranking", "ランキングを見る"]}>{themes ? "場所の情報を集めているところです。" : "読み込めませんでした。時間をおいて再度お試しください。"}</Empty>}
    </main>
  );
}
