"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { browserBase, yen } from "../../lib/api";
import { savePlan } from "../../lib/store";

interface PlanItem {
  sequence: number;
  day: number;
  kind: string;
  label: string;
  start_time?: string | null;
  end_time?: string | null;
  estimated_cost: number | null;
  travel_time: number;
  spot_id?: string | null;
  source_url?: string | null;
}
interface Plan {
  id: string;
  origin: string;
  start_date?: string | null;
  days: number;
  transport: string;
  summary?: string | null;
  total_cost?: number | null;
  within_budget?: boolean | null;
  items: PlanItem[];
}

const ORIGINS = ["大阪", "梅田", "新大阪", "難波", "天王寺", "関西空港", "京都", "神戸", "三宮", "姫路", "奈良", "和歌山", "大津"];
const ICON: Record<string, string> = { depart: "🚉", spot: "📸", meal: "🍽", cafe: "☕", stay: "🏨", return: "🏠" };

/** "2日目 4月2日(金)" — dates are plain calendar days, so they are read as UTC. */
function dayTitle(day: number, start?: string | null) {
  if (!start) return `${day}日目`;
  const date = new Date(Date.parse(start) + (day - 1) * 86_400_000);
  return `${day}日目 ${date.toLocaleDateString("ja-JP", { timeZone: "UTC", month: "long", day: "numeric", weekday: "short" })}`;
}

export default function PlannerPage() {
  const [form, setForm] = useState({
    origin: "大阪", start_date: "", days: 1, budget: 10000, party_size: 2, transport: "train", purpose: "絶景", food: "魚", max_spots: 3,
  });
  const [plan, setPlan] = useState<Plan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const planId = new URLSearchParams(window.location.search).get("plan");
    if (!planId) return;
    fetch(`${browserBase()}/api/v1/planner/${planId}`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((p) => p && setPlan(p))
      .catch(() => {});
  }, []);

  async function generate() {
    setLoading(true); setError(null); setPlan(null);
    try {
      const res = await fetch(`${browserBase()}/api/v1/planner/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, start_date: form.start_date || null }),
      });
      if (!res.ok) {
        const detail = (await res.json().catch(() => null))?.detail;
        setError(typeof detail === "string" ? detail : res.status === 422
          ? "入力内容を確認してください（予算は0円以上、人数は1〜20人、1日のスポット数は1〜4）"
          : `生成に失敗しました (${res.status})`);
        return;
      }
      setPlan(await res.json());
    } catch {
      setError("サーバーに接続できませんでした。時間をおいてもう一度お試しください。");
    } finally {
      setLoading(false);
    }
  }

  const set = (k: string, v: string | number) => setForm({ ...form, [k]: v });
  // The nights are never part of the total, so they are not "unknown" either.
  const unknown = plan?.items.filter((i) => i.estimated_cost == null && i.kind !== "stay").length ?? 0;
  const sum = (kind: string) => plan?.items.reduce((n, i) => n + (i.kind === kind ? i.estimated_cost ?? 0 : 0), 0) ?? 0;
  const [food, entrance] = [sum("meal"), sum("spot")];
  const days = [...new Set(plan?.items.map((i) => i.day))];
  const sources = plan?.items.filter((i) => i.source_url) ?? [];

  return (
    <main>
      <h1>AI旅行プランナー</h1>
      <p className="small muted">DBに登録された実データだけでプランを作ります（存在しない場所は追加しません）。</p>

      <div className="card" style={{ gap: "0.6rem" }}>
        <label className="small">出発地
          <input value={form.origin} list="origins" onChange={(e) => set("origin", e.target.value)} style={inp} />
          <datalist id="origins">{ORIGINS.map((o) => <option key={o} value={o} />)}</datalist>
        </label>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <label className="small">日数
            <select value={form.days} onChange={(e) => set("days", Number(e.target.value))} style={inp}>
              <option value={1}>日帰り</option>
              {[2, 3, 4, 5].map((d) => <option key={d} value={d}>{d - 1}泊{d}日</option>)}
            </select>
          </label>
          <label className="small">出発日（任意）
            <input type="date" value={form.start_date} onChange={(e) => set("start_date", e.target.value)} style={inp} />
          </label>
          <label className="small">予算（全員の合計・円）
            <input type="number" min={0} value={form.budget} onChange={(e) => set("budget", Number(e.target.value))} style={inp} />
          </label>
          <label className="small">人数
            <input type="number" min={1} max={20} value={form.party_size} onChange={(e) => set("party_size", Number(e.target.value))} style={inp} />
          </label>
          <label className="small">1日のスポット数
            <input type="number" min={1} max={4} value={form.max_spots} onChange={(e) => set("max_spots", Number(e.target.value))} style={inp} />
          </label>
        </div>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <label className="small">移動
            <select value={form.transport} onChange={(e) => set("transport", e.target.value)} style={inp}>
              <option value="train">電車</option><option value="car">車</option><option value="walk">徒歩</option>
            </select>
          </label>
          <label className="small">目的
            <input value={form.purpose} onChange={(e) => set("purpose", e.target.value)} style={inp} />
          </label>
          <label className="small">食事
            <input value={form.food} onChange={(e) => set("food", e.target.value)} style={inp} />
          </label>
        </div>
        <button onClick={generate} disabled={loading} style={btn}>
          {loading ? "生成中…" : "プランを生成"}
        </button>
      </div>

      {error && <p className="muted small">{error}</p>}

      {plan && (
        <section style={{ marginTop: "1.25rem" }}>
          <h2>プラン</h2>
          <p>{plan.summary}</p>
          <div className="tagrow">
            <span className={`badge ${plan.within_budget ? "official" : plan.within_budget === false ? "hot" : ""}`}>
              合計 約{yen(plan.total_cost)}{unknown > 0 && `＋料金不明${unknown}件`}
              {plan.within_budget != null && `（${plan.within_budget ? "予算内" : "予算超過"}）`}
            </span>
            <button
              className="fav"
              onClick={() => {
                savePlan({ id: plan.id, origin: plan.origin, summary: plan.summary ?? undefined, at: Date.now() });
                setSaved(true);
                setTimeout(() => setSaved(false), 2000);
              }}
            >
              {saved ? "★ 保存しました" : "☆ このプランを保存"}
            </button>
          </div>

          <p className="small muted">
            内訳: 交通 約{yen((plan.total_cost ?? 0) - food - entrance)}・昼食 {yen(food)}・入場 {yen(entrance)}
            （目安。夕食{plan.days > 1 && "と宿泊費"}は含みません）
          </p>

          {days.map((day) => (
          <div key={day} style={{ marginTop: "1rem" }}>
            {plan.days > 1 && <h3>{dayTitle(day, plan.start_date)}</h3>}
            {plan.items.filter((it) => it.day === day).map((it) => (
              <div key={it.sequence} className="card" style={{ marginBottom: "0.5rem", flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
                <div>
                  <div className="title">{ICON[it.kind] ?? "•"} {it.start_time} {it.label}</div>
                  <div className="small muted">
                    {[
                      it.travel_time > 0 && `移動 ${it.travel_time}分`,
                      it.kind === "stay" ? "宿は各自で予約してください"
                        : it.estimated_cost == null ? "料金不明" : it.estimated_cost > 0 && yen(it.estimated_cost),
                    ].filter(Boolean).join(" · ")}
                    {it.spot_id && <> <Link href={`/spots/${it.spot_id}`}>詳細</Link></>}
                  </div>
                </div>
                {it.source_url && <a className="badge" href={it.source_url} target="_blank" rel="noreferrer">出典</a>}
              </div>
            ))}
          </div>
          ))}

          {sources.length > 0 && (
            <p className="small muted">使用した情報源: {sources.length} 件（各項目の「出典」から確認できます）</p>
          )}
        </section>
      )}
    </main>
  );
}

const inp: React.CSSProperties = {
  display: "block", marginTop: 4, padding: "0.4rem 0.5rem", background: "#0f1626",
  color: "inherit", border: "1px solid var(--border)", borderRadius: 8, minWidth: 120,
};
const btn: React.CSSProperties = {
  padding: "0.6rem 1rem", background: "var(--accent)", color: "#04121f", border: "none",
  borderRadius: 8, fontWeight: 700, cursor: "pointer", alignSelf: "flex-start",
};
