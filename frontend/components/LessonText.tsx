import Link from "next/link";
import type { Lesson } from "../lib/api";
import { day } from "../lib/labels";
import { Pages } from "./GuideText";

/** What the place means in history, at school and in the world, and for whom it is worth a visit. */
export function LessonText({ lesson: l }: { lesson: Lesson }) {
  const opened = l.sources.filter((s) => s.opened), rest = l.sources.filter((s) => !s.opened);
  return (
    <section>
      <h2>この場所から学べること</h2>
      <dl className="points">
        <div><dt>歴史の中での意味</dt><dd>{l.meaning}。</dd></div>
        <div><dt>世界での位置づけ</dt><dd>{l.world ? `${l.world}。` : "世界遺産には入っていません。"}</dd></div>
        <div><dt>この場所のよさ</dt><dd>{l.charm}。</dd></div>
        <div><dt>見るときのこつ</dt><dd>{l.see}。</dd></div>
        <div>
          <dt>学校で習う内容とのつながり</dt>
          {l.units.map((u) => (
            <dd key={u.id}>
              <Link className="link-inline tap" href={`/learn?unit=${u.id}`}>{u.label}</Link>（<a href={u.url} target="_blank" rel="noreferrer" className="link-inline">{u.grade}</a>）{u.text}。
            </dd>
          ))}
        </div>
        <div><dt>こんな人に</dt><dd>{l.who.map((w, i) => <span key={w.id}>{i > 0 && "、"}<Link className="link-inline tap" href={`/learn?who=${w.id}`}>{w.label}</Link></span>)}</dd></div>
      </dl>
      <p className="sources">
        {opened.length > 0
          ? <>{day(l.as_of)}に次のページを確かめ、広く知られた歴史と合わせて、AIがまとめた文章です。<Pages of={opened} /></>
          : <>{day(l.as_of)}に検索結果と広く知られた歴史をもとに、AIがまとめた文章です。</>}
        {rest.length > 0 && <><br />次のページの中身は、まだ確かめていません。<Pages of={rest} /></>}
        <br />「よさ」と「こんな人に」は、このサイトの考えです。学校で習う内容は、文部科学省の学習指導要領の項目です。
      </p>
    </section>
  );
}
