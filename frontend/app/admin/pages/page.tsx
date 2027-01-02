import Link from "next/link";
import { CollectButton, SeenButton } from "../../../components/admin/PageButtons";
import { requireAdmin } from "../../../lib/admin";
import { api } from "../../../lib/api";

export const dynamic = "force-dynamic";

interface Item {
  id: string; name: string; price_text: string | null;
  low?: number | null; high?: number | null; opening_hours?: string | null; hours_note?: string | null; today?: string;
  start_at?: string; end_at?: string | null; time_text?: string | null;
}
interface WatchedPage {
  url: string; kind: "place" | "event" | "manual" | "eatery"; names: string[]; note: string | null; checked_on: string | null;
  changed: boolean; changed_at: string | null; read_at: string | null; problem: string | null;
  gone: string[]; came: string[]; items: Item[];
}
interface Pages { pages: WatchedPage[]; request: { requested_at: string; started_at: string | null; finished_at: string | null } | null; }

const day = new Intl.DateTimeFormat("ja-JP", { dateStyle: "medium", timeZone: "Asia/Tokyo" });
const time = new Intl.DateTimeFormat("ja-JP", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Tokyo" });
const sentences = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).map((s) => s!.replace(/。$/, "")).join("。");
const on = (value: string | null) => (value ? day.format(new Date(value)) : "まだ");

function yen(item: Item): string {
  if (item.price_text) return item.price_text;
  if (item.high == null) return "料金は不明";
  return item.high === 0 ? "無料" : `${item.high.toLocaleString()}円`;
}

function shown(page: WatchedPage, item: Item): string {
  if (page.kind === "event") {
    const until = item.end_at && item.end_at !== item.start_at ? `〜${item.end_at}` : "";
    return sentences(`${item.start_at}${until}`, item.time_text, yen(item));
  }
  return sentences(yen(item), item.today ? `今日 ${item.today}` : "営業時間は不明", item.hours_note);
}

function Site({ page }: { page: WatchedPage }) {
  if (!page.items.length) return <p className="muted">このサイトには出ていません</p>;
  const kind = page.kind === "event" ? "events" : "spots";
  return page.items.map((item) => (
    <p key={item.id}>
      {page.items.length > 1 && `${item.name}: `}{shown(page, item)}{" "}
      {page.kind !== "eatery" && <Link className="link-inline" href={`/admin/${kind}/${item.id}`} prefetch={false} aria-label={`${item.name}を直す`}>直す</Link>}
    </p>
  ));
}

const Official = ({ page }: { page: WatchedPage }) => (
  <a className="link-inline" href={page.url} target="_blank" rel="noopener noreferrer">{page.names.slice(0, 3).join("、")}{page.names.length > 3 && ` ほか${page.names.length - 3}件`}</a>
);

export default async function AdminPages() {
  await requireAdmin();
  const data = await api.admin<Pages>("pages");
  if (!data) return <main><h1>公式ページ</h1><p className="muted">読み込めませんでした。</p></main>;

  const { pages, request } = data;
  const changed = pages.filter((p) => p.changed);
  const unread = pages.filter((p) => !p.changed && (p.kind === "manual" || p.problem));
  const rest = pages.filter((p) => !p.changed && p.kind !== "manual" && !p.problem);
  const running = !!request && !request.finished_at && Date.now() - Date.parse(request.requested_at) < 3 * 3600_000;

  return (
    <main>
      <h1>公式ページ</h1>
      <p>料金・営業時間・イベントのもとになった公式ページです。週に1度（飲食店のページは4週に1度）読みに行き、料金・時間・休みの記述が前と変わったものを上に出します。サイトの値は自動では変わりません。飲食店の値は <code>collector/sources/data/checked_eateries.json</code> で直します。</p>
      <CollectButton running={running} />
      <p className="small muted">
        すべての情報源を集め直し、下の公式ページも全部読み直します。10分ほどかかります。
        {running ? `${time.format(new Date(request.requested_at))} に受け付けました。終わったらこのページを開き直してください。`
          : request?.finished_at && `前回は ${time.format(new Date(request.finished_at))} に終わりました。`}
      </p>

      <h2>変わったページ（{changed.length}件）</h2>
      {changed.length ? (
        <ul className="changes">
          {changed.map((p) => (
            <li key={p.url}>
              <h3><Official page={p} /></h3>
              <dl>
                {p.gone.length > 0 && <><dt>消えた記述</dt><dd>{p.gone.slice(0, 12).map((l) => <p key={l}>{l}</p>)}{p.gone.length > 12 && <p>ほか{p.gone.length - 12}行</p>}</dd></>}
                {p.came.length > 0 && <><dt>増えた記述</dt><dd>{p.came.slice(0, 12).map((l) => <p key={l}>{l}</p>)}{p.came.length > 12 && <p>ほか{p.came.length - 12}行</p>}</dd></>}
                <dt>今の表示</dt><dd><Site page={p} /></dd>
                <dt>気づいた日</dt><dd>{on(p.changed_at)}</dd>
              </dl>
              <SeenButton url={p.url} name={p.names[0]} />
            </li>
          ))}
        </ul>
      ) : <p className="muted">まだ見ていない変化はありません。</p>}

      <h2>自動で読めないページ（{unread.length}件）</h2>
      {unread.length > 0 && (
        <>
          <p>名前を押すと公式ページが開きます。ときどき見て、違っていたら「直す」から直してください。</p>
          <table className="admin">
            <thead><tr><th>公式ページ</th><th>今の表示</th><th>理由</th><th>確かめた日</th><th>確認</th></tr></thead>
            <tbody>
              {unread.map((p) => (
                <tr key={p.url}>
                  <td><Official page={p} /></td><td><Site page={p} /></td><td>{p.problem ?? p.note}</td><td>{p.checked_on ? on(p.checked_on) : "—"}</td>
                  <td><SeenButton url={p.url} name={p.names[0]} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <h2>変化のないページ（{rest.length}件）</h2>
      <table className="admin">
        <thead><tr><th>公式ページ</th><th>今の表示</th><th>確かめた日</th><th>読んだ日</th></tr></thead>
        <tbody>
          {rest.map((p) => (
            <tr key={p.url}>
              <td><Official page={p} /></td><td><Site page={p} /></td><td>{p.kind === "event" && !p.checked_on ? "—" : on(p.checked_on)}</td><td>{on(p.read_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
