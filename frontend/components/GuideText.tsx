import type { Guide } from "../lib/api";
import { day } from "../lib/labels";

function Points({ title, of }: { title: string; of: Guide["highlights"] }) {
  if (!of.length) return null;
  return (
    <section>
      <h2>{title}</h2>
      <dl className="points">{of.map((p) => <div key={p.name}><dt>{p.name}</dt><dd>{p.text}</dd></div>)}</dl>
    </section>
  );
}

export function Pages({ of }: { of: Guide["sources"] }) {
  return of.map((s, i) => <span key={s.url}>{i > 0 && "、"}<a href={s.url} target="_blank" rel="noreferrer">{s.label}</a></span>);
}

/** What to see, what to do and the story of a place, with the pages it was written from. */
export function GuideText({ guide: g }: { guide: Guide }) {
  const opened = g.sources.filter((s) => s.opened), rest = g.sources.filter((s) => !s.opened);
  return (
    <>
      <Points title="見どころ" of={g.highlights} />
      <Points title="できること・行く前に" of={g.activities} />
      {g.story && (
        <section>
          <h2>歴史</h2>
          <p className="spot-text">{g.story}</p>
          {g.story_en && <details className="english"><summary className="link-inline tap" lang="en">Read in English</summary><p className="spot-text" lang="en">{g.story_en}</p></details>}
        </section>
      )}
      <p className="sources">
        {opened.length > 0
          ? <>{day(g.as_of)}に次のページを確かめて、AIがまとめた文章です。<Pages of={opened} /></>
          : <>{day(g.as_of)}に検索結果をもとに、AIがまとめた文章です。</>}
        {rest.length > 0 && <><br />次のページの中身は、まだ確かめていません。行く前に見てください。<Pages of={rest} /></>}
      </p>
    </>
  );
}
