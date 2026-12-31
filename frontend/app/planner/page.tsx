"use client";

import { Bookmark } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { RouteMap } from "../../components/AreaMap";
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
  cost_assumed?: boolean;
  travel_time: number;
  spot_id?: string | null;
  restaurant_id?: string | null;
  source_url?: string | null;
  lat?: number | null;
  lng?: number | null;
}
interface Plan {
  id: string;
  origin: string;
  origin_lat?: number | null;
  origin_lng?: number | null;
  start_date?: string | null;
  days: number;
  transport: string;
  summary?: string | null;
  total_cost?: number | null;
  within_budget?: boolean | null;
  budget?: number | null;
  items: PlanItem[];
}

const ORIGINS = ["大阪", "梅田", "新大阪", "難波", "天王寺", "関西空港", "京都", "神戸", "三宮", "姫路", "奈良", "和歌山", "大津", "近江八幡", "彦根", "白浜", "紀伊勝浦"];

// Only suggestions: other words are looked for in the names and descriptions.
const PURPOSES = ["絶景", "夜景", "歴史", "お寺", "神社", "お城", "温泉", "自然", "海", "山", "桜", "紅葉", "花", "美術館", "博物館", "水族館", "動物園", "遊園地", "庭園", "家族", "デート"];
const FOODS = ["魚", "寿司", "肉", "ラーメン", "うどん", "そば", "お好み焼き", "串カツ", "京料理", "湯豆腐", "うなぎ", "天ぷら", "カレー", "洋食", "カフェ", "甘味", "ベジタリアン"];

const START = {
  origin: "大阪", start_date: "", days: 1, budget: 10000, party_size: 2, transport: "train", purpose: "絶景", food: "魚", meal_budget: 1500, max_spots: 3,
};
type Form = typeof START;

/** A trip described in the address, e.g. /planner?origin=京都&purpose=歴史 */
function asked(query: URLSearchParams): Form | null {
  if (!query.has("origin")) return null;
  const form: Record<string, string | number> = { ...START, food: "" };
  for (const [key, value] of query) if (key in START) form[key] = typeof START[key as keyof Form] === "number" ? Number(value) : value;
  return form as Form;
}

/** "2日目 4月2日(金)" — dates are plain calendar days, so they are read as UTC. */
function dayTitle(day: number, start?: string | null) {
  if (!start) return `${day}日目`;
  const date = new Date(Date.parse(start) + (day - 1) * 86_400_000);
  return `${day}日目 ${date.toLocaleDateString("ja-JP", { timeZone: "UTC", month: "long", day: "numeric", weekday: "short" })}`;
}

/** What the summary adds to the figures shown beside it: one remark per sentence. */
function planNotes({ origin, summary }: Plan): string[] {
  const sentences = (summary ?? "").replace("。行く前に", "、行く前に").split("。").map((t) => t.trim()).filter(Boolean);
  const own = sentences[0]?.startsWith(`${origin}発 `) && sentences[1]?.includes("スポット、合計");
  return (own ? sentences.slice(2) : sentences).map((t) => `${t}。`);
}

/** The outline of a plan while it is being made. */
function PlanSkeleton() {
  return (
    <div className="spot" style={{ marginTop: "2.75rem" }} aria-hidden="true">
      <ol className="timeline">
        {[0, 1, 2, 3].map((i) => (
          <li key={i}>
            <span className="skeleton" style={{ height: "1.4rem", marginTop: "0.35rem" }} />
            <span className="dot">{""}</span>
            <span className="skeleton" style={{ height: "3.2rem", maxWidth: "18rem" }} />
          </li>
        ))}
      </ol>
      <div className="skeleton" style={{ height: "13rem" }} />
    </div>
  );
}

export default function PlannerPage() {
  const [form, setForm] = useState<Form>(START);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const query = new URLSearchParams(window.location.search);
    const planId = query.get("plan");
    const trip = asked(query);
    if (!planId && trip) {
      setForm(trip);
      generate(trip);
    }
    if (!planId) return;
    fetch(`${browserBase()}/api/v1/planner/${planId}`, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((p) => p && setPlan(p))
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only what the page was opened with
  }, []);

  async function generate(trip: Form) {
    setLoading(true); setError(null); setPlan(null);
    try {
      const res = await fetch(`${browserBase()}/api/v1/planner/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...trip, start_date: trip.start_date || null }),
      });
      if (!res.ok) {
        const detail = (await res.json().catch(() => null))?.detail;
        setError(typeof detail === "string" ? detail : res.status === 422
          ? "入力内容を確認してください（予算は0円以上、昼食の予算は300円以上、人数は1〜20人、1日のスポット数は1〜4）"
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

  const originError = !!error?.startsWith("出発地「");
  const set = (k: string, v: string | number) => setForm({ ...form, [k]: v });
  // The nights are never part of the total, so they are not "unknown" either.
  const unknown = plan?.items.filter((i) => i.estimated_cost == null && i.kind !== "stay").length ?? 0;
  const sum = (kind: string) => plan?.items.reduce((n, i) => n + (i.kind === kind ? i.estimated_cost ?? 0 : 0), 0) ?? 0;
  const [food, entrance] = [sum("meal"), sum("spot")];
  // Lunch somewhere near a spot has no place of its own.
  const numbered = plan?.items.filter((i) => i.kind === "spot" || i.restaurant_id) ?? [];
  const days = [...new Set(plan?.items.map((i) => i.day))];

  return (
    <main>
      <h1>旅プランを作る</h1>
      <p className="lead">出発地と予算などを入れると、時間内に回れる順番を出します。使うのは、このサイトに載っている場所だけです。</p>

      <form className="panel" onSubmit={(e) => { e.preventDefault(); generate(form); }}>
        {originError && <p id="origin-error" className="field-error" role="alert">{error}</p>}
        <div className="form-grid">
          <label className="field">出発地
            <input value={form.origin} list="origins" required onChange={(e) => set("origin", e.target.value)}
              aria-invalid={originError} aria-describedby={originError ? "origin-error" : undefined} />
            <datalist id="origins">{ORIGINS.map((o) => <option key={o} value={o} />)}</datalist>
          </label>
          <label className="field">日数
            <select value={form.days} onChange={(e) => set("days", Number(e.target.value))}>
              <option value={1}>日帰り</option>
              {[2, 3, 4, 5].map((d) => <option key={d} value={d}>{d - 1}泊{d}日</option>)}
            </select>
          </label>
          <label className="field">出発日（任意）
            <input type="date" value={form.start_date} onChange={(e) => set("start_date", e.target.value)} />
          </label>
          <label className="field">人数
            <input type="number" min={1} max={20} value={form.party_size} onChange={(e) => set("party_size", Number(e.target.value))} />
          </label>
          <label className="field">予算（全員・円）
            <input type="number" min={0} step={1000} value={form.budget} onChange={(e) => set("budget", Number(e.target.value))} />
          </label>
          <label className="field">移動
            <select value={form.transport} onChange={(e) => set("transport", e.target.value)}>
              <option value="train">電車</option><option value="car">車</option><option value="walk">徒歩</option>
            </select>
          </label>
          <label className="field">見たいもの
            <input value={form.purpose} list="purposes" placeholder="絶景、歴史、温泉など" onChange={(e) => set("purpose", e.target.value)} />
            <datalist id="purposes">{PURPOSES.map((o) => <option key={o} value={o} />)}</datalist>
          </label>
          <label className="field">食べたいもの
            <input value={form.food} list="foods" placeholder="魚、肉、ラーメンなど" onChange={(e) => set("food", e.target.value)} />
            <datalist id="foods">{FOODS.map((o) => <option key={o} value={o} />)}</datalist>
          </label>
          <label className="field">昼食の予算（1人）
            <input type="number" min={300} max={100000} step={100} value={form.meal_budget} onChange={(e) => set("meal_budget", Number(e.target.value))} />
          </label>
          <label className="field">1日に回る数
            <input type="number" min={1} max={4} value={form.max_spots} onChange={(e) => set("max_spots", Number(e.target.value))} />
          </label>
          <button className="primary" disabled={loading}>
            {loading ? "作っています…" : "プランを作る"}
          </button>
        </div>
      </form>

      {error && !originError && <p className="alert" role="alert" style={{ marginTop: "1.25rem" }}>{error}</p>}
      <p className="visually-hidden" role="status">{loading ? "プランを作っています" : plan ? "プランができました" : ""}</p>
      {loading && <PlanSkeleton />}

      {plan && (
        <section>
          <h2>{plan.origin}発の{plan.days > 1 ? `${plan.days - 1}泊${plan.days}日` : "日帰り"}プラン</h2>
          <div className="spot">
            <div>
          {days.map((day) => (
            <div key={day}>
              {plan.days > 1 && <h3 className="plan-day">{dayTitle(day, plan.start_date)}</h3>}
              <ol className="timeline">
                {plan.items.filter((it) => it.day === day).map((it) => {
                  const number = numbered.indexOf(it) + 1; // the same as on the map
                  const name = it.label.replace(/^(観光|昼食|食事): /, "");
                  return (
                    <li key={it.sequence} className={number ? "stop" : undefined}>
                      <time>{it.start_time}</time>
                      <span className="dot">{number || null}</span>
                      <div>
                        <h3 className="name">{it.spot_id ? <Link href={`/spots/${it.spot_id}`} className="link-inline tap">{name}</Link> : name}</h3>
                        <div className="facts-line">
                          {it.kind === "meal" && <span>{it.label.split(":")[0]}</span>}
                          {(it.kind === "spot" || it.kind === "meal") && <span>{it.end_time}まで</span>}
                          {it.travel_time > 0 && <span>移動 {it.travel_time}分</span>}
                          {it.kind === "stay" ? <span>宿は各自で予約してください</span>
                            : it.estimated_cost == null ? <span>料金不明</span> : it.estimated_cost > 0 && <span>{yen(it.estimated_cost)}{it.cost_assumed && "（昼食の予算）"}</span>}
                          {it.source_url && <a className="link-inline" href={it.source_url} target="_blank" rel="noreferrer">出典</a>}
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ol>
            </div>
          ))}
            </div>
          <aside className="info" aria-label="地図、費用と注意">
            {numbered.every((i) => i.lat != null && i.lng != null) && (
              <RouteMap label={`回る順番: ${numbered.map((i, n) => `${n + 1} ${i.label.replace(/^[^:]+: /, "")}`).join("、")}`}
                stops={numbered.map((i) => ({ lat: i.lat!, lng: i.lng! }))}
                from={plan.origin_lat != null && plan.origin_lng != null ? { lat: plan.origin_lat, lng: plan.origin_lng } : null} />
            )}
            <p className="plan-total">約{yen(plan.total_cost)}{unknown > 0 && <small>＋料金不明 {unknown}件</small>}</p>
            <div className="tagrow">
              {plan.within_budget != null && <span className={`badge ${plan.within_budget ? "official" : "hot"}`}>{plan.within_budget ? "予算内" : "予算超過"}</span>}
              {plan.within_budget == null && plan.budget != null && <span className="badge ref">料金不明のため、予算内か判断できません</span>}
              <button
                type="button" className={`fav ${saved ? "on" : ""}`}
                onClick={() => {
                  savePlan({ id: plan.id, origin: plan.origin, summary: plan.summary ?? undefined, at: Date.now() });
                  setSaved(true);
                  setTimeout(() => setSaved(false), 2000);
                }}
              >
                <Bookmark size={17} fill={saved ? "currentColor" : "none"} />{saved ? "保存しました" : "このプランを保存"}
              </button>
            </div>
            <p className="small muted" style={{ margin: "0.4rem 0 0.9rem" }}>
              交通 約{yen((plan.total_cost ?? 0) - food - entrance)}・昼食 {yen(food)}・入場 {yen(entrance)}
              （目安。夕食{plan.days > 1 && "と宿泊費"}は含みません）
            </p>
            <ul className="plan-notes">{planNotes(plan).map((n) => <li key={n}>{n}</li>)}</ul>
          </aside>
          </div>
        </section>
      )}
    </main>
  );
}
