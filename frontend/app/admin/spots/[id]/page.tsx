import Link from "next/link";
import { notFound } from "next/navigation";
import { EditForm, type Field } from "../../../../components/admin/EditForm";
import { requireAdmin } from "../../../../lib/admin";
import { api } from "../../../../lib/api";
import { CATEGORIES, TRAVEL_TYPES } from "../../../../lib/categories";
import { STATUSES } from "../../../../lib/statuses";

const SEASONS = { spring: "春", summer: "夏", autumn: "秋", winter: "冬" };
const LIST_HINT = "「、」で区切って入力";

const BASIC: Field[] = [
  { name: "status", label: "公開状態", type: "select", options: STATUSES, required: true },
  { name: "name", label: "名前", type: "text" },
  { name: "description", label: "説明", type: "long" },
  { name: "category", label: "カテゴリ", type: "select", options: CATEGORIES },
  { name: "subcategory", label: "種類", type: "text", hint: "例: temple, viewpoint, aquarium。旅行タイプの自動判定に使います" },
  { name: "best_season", label: "おすすめの季節", type: "select", options: { ...SEASONS, all: "通年" } },
  { name: "recommended_stay_minutes", label: "滞在の目安（分）", type: "number" },
  { name: "estimated_budget_min", label: "予算の下限（円）", type: "number", hint: "無料なら 0" },
  { name: "estimated_budget_max", label: "予算の上限（円）", type: "number" },
  { name: "price_text", label: "料金の説明", type: "text", hint: "例: 大人600円、中学生以下無料" },
  { name: "opening_hours", label: "営業時間", type: "text", hint: '例: Tu-Su 09:00-17:00（火〜日）、Mo-Fr 10:00-18:00; Sa,Su 09:00-20:00、24/7（24時間）。月曜休みで、祝日なら翌日が休み: Tu-Su 09:00-17:00; Mo off "祝日なら翌日"; PH 09:00-17:00' },
  { name: "hours_note", label: "営業時間の補足", type: "text", hint: "例: 年末年始は休館" },
  { name: "access_text", label: "アクセス", type: "long" },
  { name: "official_url", label: "公式サイト", type: "url" },
];
const ANALYSIS: Field[] = [
  { name: "analysis.summary", label: "要約", type: "long" },
  { name: "analysis.tags", label: "タグ", type: "list", hint: LIST_HINT },
  { name: "analysis.travel_types", label: "旅行タイプ", type: "checks", options: TRAVEL_TYPES },
  { name: "analysis.best_season", label: "季節（ランキング用）", type: "checks", options: SEASONS },
  { name: "analysis.food_tags", label: "食のタグ", type: "list", hint: LIST_HINT },
];

type Values = Record<string, string | number | string[] | null>;

export default async function EditSpot({ params }: { params: Promise<{ id: string }> }) {
  await requireAdmin();
  const { id } = await params;
  const spot = await api.admin<Values & { analysis: (Values & { reviewed: boolean }) | null; locked: boolean }>(`spots/${encodeURIComponent(id)}`);
  if (!spot) notFound();
  const { analysis, ...rest } = spot;
  const initial = { ...rest } as unknown as Values;
  for (const [key, value] of Object.entries(analysis ?? {})) initial[`analysis.${key}`] = value as Values[string];
  // Lists compare by content, whatever order they were stored in.
  for (const f of ANALYSIS) {
    if (f.type === "checks") initial[f.name] = [...((initial[f.name] as string[] | null) ?? [])].sort();
    else if (f.type === "list") initial[f.name] ??= [];
  }

  // Sample spots have no source to go back to, but the AI can judge them again.
  const undo = spot.source_key != null
    ? spot.locked || analysis?.reviewed ? {
        label: "自動更新に戻す",
        confirm: "手で直した内容は、次回の自動収集とAIの判定で置き換わります。公開状態はそのままです。よろしいですか？",
        done: "自動更新に戻しました。次回の収集で反映されます。",
      } : null
    : analysis?.reviewed ? {
        label: "AIの判定に戻す",
        confirm: "手で直した要約・タグなどは、次回のAIの判定で置き換わります。基本情報はそのままです。よろしいですか？",
        done: "AIの判定に戻しました。1時間以内に反映されます。",
      } : null;

  return (
    <main>
      <Link href="/admin/spots" prefetch={false} className="small muted">← スポットの一覧</Link>
      <h1>{String(spot.name)}</h1>
      <p className="small muted">
        {String(spot.prefecture ?? "地域不明")} · 出典: {String(spot.source_key ?? "見本データ")}
        {spot.locked && " · 手で編集済み（自動更新は停止中）"}
        {spot.status === "published" && <> · <a href={`/spots/${id}`} target="_blank" className="link-inline">サイトで見る ↗</a></>}
      </p>
      <EditForm kind="spots" id={id} initial={initial} undo={undo}
        sections={[
          { title: "基本情報", note: "保存すると、このスポットは自動収集で上書きされなくなります。", fields: BASIC },
          { title: "AIの判定", note: "直した内容は「人が確認済み」になり、AIは上書きしません。", fields: ANALYSIS },
        ]} />
    </main>
  );
}
