import Link from "next/link";
import { PAGE_SIZE } from "../../lib/admin";

/** Search box, filters and paging for an admin list. A plain form: no script needed. */
export function AdminList({ path, values, statuses, page, total, search = true, children }: {
  path: string;
  values: Record<string, string>;
  statuses: Record<string, string>;
  page: number;
  total: number | null;
  search?: boolean;
  children: React.ReactNode;
}) {
  const href = (n: number) => `${path}?${new URLSearchParams({ ...values, page: String(n) })}`;
  const pages = Math.max(1, Math.ceil((total ?? 0) / PAGE_SIZE));
  return (
    <>
      <form action={path} className="filters">
        {search && (
          <label className="filter"><span>名前</span>
            <input name="q" type="search" defaultValue={values.q ?? ""} maxLength={100} />
          </label>
        )}
        <label className="filter"><span>状態</span>
          <select name="status" defaultValue={values.status ?? ""}>
            <option value="">すべて</option>
            {Object.entries(statuses).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </label>
        {search && (
          <label className="filter"><span>編集</span>
            <select name="locked" defaultValue={values.locked ?? ""}>
              <option value="">すべて</option>
              <option value="true">手で編集したもの</option>
              <option value="false">自動更新中</option>
            </select>
          </label>
        )}
        <button className="primary">絞り込む</button>
      </form>
      {total === null ? (
        <p className="muted">読み込めませんでした。</p>
      ) : (
        <>
          <p className="small muted">{total.toLocaleString()} 件</p>
          {children}
          {pages > 1 && (
            <nav className="pager" aria-label="ページ">
              {page > 1 && <Link href={href(page - 1)}>← 前へ</Link>}
              <span className="small muted">{page} / {pages}</span>
              {page < pages && <Link href={href(page + 1)}>次へ →</Link>}
            </nav>
          )}
        </>
      )}
    </>
  );
}
