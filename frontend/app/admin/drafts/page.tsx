import { AdminList } from "../../../components/admin/AdminList";
import { DraftButtons } from "../../../components/admin/DraftButtons";
import { adminPage, requireAdmin } from "../../../lib/admin";

const PLATFORMS: Record<string, string> = { xiaohongshu: "📕 小红书", wechat: "📗 微信公众号", video_script: "🎬 60秒動画台本" };
const STATUSES = { draft: "未確認", approved: "承認済み", rejected: "却下" };

interface Draft { spot_id: string; spot_name: string; platform: string; title: string | null; body: Record<string, unknown>; status: keyof typeof STATUSES; }

/** Drafts differ by platform; show whatever sections one has. */
function Text({ value }: { value: unknown }) {
  if (Array.isArray(value)) return <>{value.map((v, i) => <div key={i}><Text value={v} /></div>)}</>;
  if (value && typeof value === "object") return <>{Object.values(value).map(String).join(" · ")}</>;
  return <>{String(value ?? "")}</>;
}

export default async function AdminDrafts({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  await requireAdmin();
  const { page, values, data } = await adminPage<Draft>("drafts", await searchParams, ["status"]);
  return (
    <main>
      <h1>中国語の下書き</h1>
      <p className="small muted">承認しても自動では投稿されません。同じスポットで作り直すと「未確認」に戻ります。</p>
      <AdminList path="/admin/drafts" values={values} statuses={STATUSES} page={page} total={data?.total ?? null} search={false}>
        {data?.items.map((d) => (
          <article key={`${d.spot_id}-${d.platform}`} className="card" style={{ marginBottom: "0.75rem" }}>
            <div className="section-head">
              <span className="title">{PLATFORMS[d.platform] ?? d.platform} — {d.spot_name}</span>
              <span className="badge">{STATUSES[d.status] ?? d.status}</span>
            </div>
            <details>
              <summary>{d.title ?? "内容を見る"}</summary>
              <dl className="draft" lang="zh-CN">
                {Object.entries(d.body).filter(([k]) => !k.startsWith("_")).map(([k, v]) => (
                  <div key={k}><dt>{k}</dt><dd><Text value={v} /></dd></div>
                ))}
              </dl>
            </details>
            <DraftButtons spotId={d.spot_id} platform={d.platform} status={d.status} />
          </article>
        ))}
      </AdminList>
    </main>
  );
}
