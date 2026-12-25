import Link from "next/link";
import { notFound } from "next/navigation";
import { EditForm, type Field } from "../../../../components/admin/EditForm";
import { requireAdmin } from "../../../../lib/admin";
import { api } from "../../../../lib/api";
import { EVENT_KINDS } from "../../../../lib/eventKinds";
import { STATUSES, statusLabel } from "../../../../lib/statuses";

const FIELDS: Field[] = [
  { name: "status", label: "公開状態", type: "select", options: STATUSES, required: true },
  { name: "name", label: "名前", type: "text" },
  { name: "start_at", label: "開始日", type: "date" },
  { name: "end_at", label: "終了日", type: "date" },
  { name: "time_text", label: "時間", type: "text", hint: "例: 10:00〜16:00" },
  { name: "venue", label: "会場", type: "text" },
  { name: "price_text", label: "料金", type: "text" },
  { name: "subcategory", label: "種類", type: "select",
    options: Object.fromEntries(Object.entries(EVENT_KINDS).map(([k, [, label]]) => [k, label])) },
  { name: "description", label: "説明", type: "long" },
  { name: "official_url", label: "公式サイト", type: "url" },
];

export default async function EditEvent({ params }: { params: Promise<{ id: string }> }) {
  await requireAdmin();
  const { id } = await params;
  const event = await api.admin<Record<string, string | null> & { locked: boolean }>(`events/${encodeURIComponent(id)}`);
  if (!event) notFound();
  // "removed" is set by the collector: shown when it applies, never offered.
  const fields = FIELDS.map((f) =>
    f.name === "status" && f.type === "select" && event.status === "removed"
      ? { ...f, options: { removed: statusLabel("removed"), ...STATUSES } } : f);
  const undo = event.locked && event.source_key != null && event.source_key !== "events_seed" ? {
    label: "自動更新に戻す",
    confirm: "手で直した内容は、次回の自動収集で配布元の情報に戻ります。よろしいですか？",
    done: "自動更新に戻しました。次回の収集で反映されます。",
  } : null;
  return (
    <main>
      <Link href="/admin/events" prefetch={false} className="small muted">← イベントの一覧</Link>
      <h1>{event.name}</h1>
      <p className="small muted">
        {event.prefecture ?? "地域不明"} · 出典: {event.license_note ?? event.source_key ?? "—"}
        {event.status === "removed" && ` · ${statusLabel("removed")}されたため表示していません`}
        {event.locked && " · ✏️ 手で編集済み（自動更新は停止中）"}
      </p>
      <EditForm kind="events" id={id} initial={event as never} undo={undo}
        sections={[{ title: "イベント情報", note: "保存すると、このイベントは自動収集で上書きされなくなります。", fields }]} />
    </main>
  );
}
