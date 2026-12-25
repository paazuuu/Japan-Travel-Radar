import Link from "next/link";
import { AdminList } from "../../../components/admin/AdminList";
import { adminPage, requireAdmin } from "../../../lib/admin";
import { STATUSES, statusLabel } from "../../../lib/statuses";

interface Row { id: string; name: string; status: string; prefecture: string | null; start_at: string | null; end_at: string | null; locked: boolean; }

export default async function AdminEvents({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  await requireAdmin();
  const { page, values, data } = await adminPage<Row>("events", await searchParams, ["q", "status", "locked"]);
  return (
    <main>
      <h1>イベントの編集</h1>
      <AdminList path="/admin/events" values={values} page={page} total={data?.total ?? null}
        statuses={{ ...STATUSES, removed: statusLabel("removed") }}>
        <table className="admin">
          <thead><tr><th>名前</th><th>期間</th><th>地域</th><th>状態</th><th>編集</th></tr></thead>
          <tbody>
            {data?.items.map((e) => (
              <tr key={e.id}>
                <td><Link href={`/admin/events/${e.id}`} prefetch={false} className="link-inline">{e.name}</Link></td>
                <td>{e.start_at ?? "—"}{e.end_at && e.end_at !== e.start_at ? ` 〜 ${e.end_at}` : ""}</td>
                <td>{e.prefecture ?? "—"}</td><td>{statusLabel(e.status)}</td><td>{e.locked ? "✏️ 手で編集" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </AdminList>
    </main>
  );
}
