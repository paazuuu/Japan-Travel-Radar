import Link from "next/link";
import { AdminList } from "../../../components/admin/AdminList";
import { adminPage, requireAdmin } from "../../../lib/admin";
import { categoryLabel } from "../../../lib/categories";
import { STATUSES, statusLabel } from "../../../lib/statuses";

interface Row { id: string; name: string; status: string; category: string | null; prefecture: string | null; locked: boolean; }

export default async function AdminSpots({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  await requireAdmin();
  const { page, values, data } = await adminPage<Row>("spots", await searchParams, ["q", "status", "locked"]);
  return (
    <main>
      <h1>スポットの編集</h1>
      <AdminList path="/admin/spots" values={values} statuses={STATUSES} page={page} total={data?.total ?? null}>
        <table className="admin">
          <thead><tr><th>名前</th><th>地域</th><th>カテゴリ</th><th>状態</th><th>編集</th></tr></thead>
          <tbody>
            {data?.items.map((s) => (
              <tr key={s.id}>
                <td><Link href={`/admin/spots/${s.id}`} prefetch={false} className="link-inline">{s.name}</Link></td>
                <td>{s.prefecture ?? "—"}</td><td>{categoryLabel(s.category)}</td>
                <td>{statusLabel(s.status)}</td><td>{s.locked ? "✏️ 手で編集" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </AdminList>
    </main>
  );
}
