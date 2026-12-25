"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { save, unlock } from "../../app/admin/actions";

export type Field = {
  /** Column, or "analysis.column" for a field of the AI analysis. */
  name: string;
  label: string;
  hint?: string;
} & (
  | { type: "text" | "url" | "date" | "number" | "long" | "list" }
  | { type: "select"; options: Record<string, string>; required?: boolean }
  | { type: "checks"; options: Record<string, string> }
);

type Value = string | number | string[] | null;
type Values = Record<string, Value>;

// Text in the boxes; lists as one item per comma.
const toText = (v: Value) => (Array.isArray(v) ? v.join("、") : v == null ? "" : String(v));
const toList = (text: string) => [...new Set(text.split(/[、,\n]/).map((t) => t.trim()).filter(Boolean))];

function parse(field: Field, text: string): Value {
  if (field.type === "list" || field.type === "checks") return toList(text);
  const trimmed = text.trim();
  if (!trimmed) return null;
  return field.type === "number" ? Number(trimmed) : trimmed;
}

const equal = (a: Value, b: Value) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

export function EditForm({ kind, id, sections, initial, undo }: {
  kind: "spots" | "events";
  id: string;
  sections: { title: string; note?: string; fields: Field[] }[];
  initial: Values;
  /** Offered when there is something automatic to go back to. */
  undo: { label: string; confirm: string; done: string } | null;
}) {
  const router = useRouter();
  const [texts, setTexts] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, startTransition] = useTransition();

  // Only what differs is sent: saving one field must not overwrite another that
  // the collector refreshed since this page was opened.
  const changes: Values = {};
  for (const field of sections.flatMap((s) => s.fields)) {
    const text = texts[field.name];
    if (text === undefined) continue;
    const value = parse(field, text);
    if (!equal(value, initial[field.name])) changes[field.name] = value;
  }
  const dirty = Object.keys(changes).length > 0;

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function run(action: () => ReturnType<typeof save>, done: string) {
    setMessage(null);
    startTransition(async () => {
      const result = await action();
      setMessage({ ok: result.ok, text: result.ok ? done : result.message });
      if (result.ok) {
        setTexts({});
        router.refresh();
      }
    });
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = {};
    const analysis: Values = {};
    for (const [name, value] of Object.entries(changes)) {
      if (name.startsWith("analysis.")) analysis[name.slice("analysis.".length)] = value;
      else body[name] = value;
    }
    if (Object.keys(analysis).length > 0) body.analysis = analysis;
    run(() => save(kind, id, body), "保存しました。サイトにも反映されています。");
  }

  const text = (f: Field) => texts[f.name] ?? toText(initial[f.name] ?? null);
  const set = (f: Field, value: string) => setTexts({ ...texts, [f.name]: value });

  return (
    <form onSubmit={submit} className="edit">
      {sections.map((section) => (
        <fieldset key={section.title} disabled={busy}>
          <legend>{section.title}</legend>
          {section.note && <p className="small muted">{section.note}</p>}
          {section.fields.map((f) =>
            f.type === "checks" ? (
              <div key={f.name} role="group" aria-label={f.label} className={f.name in changes ? "changed" : ""}>
                <span className="edit-label">{f.label}</span>
                <div className="tagrow">
                  {Object.entries(f.options).map(([value, label]) => {
                    const chosen = toList(text(f));
                    return (
                      <label key={value} className="check">
                        <input type="checkbox" checked={chosen.includes(value)}
                          onChange={(e) => set(f, (e.target.checked ? [...chosen, value] : chosen.filter((c) => c !== value)).sort().join("、"))} />
                        {label}
                      </label>
                    );
                  })}
                </div>
              </div>
            ) : (
              <label key={f.name} className={f.name in changes ? "changed" : ""}>
                <span className="edit-label">{f.label}</span>
                {f.type === "select" ? (
                  <select value={text(f)} onChange={(e) => set(f, e.target.value)}>
                    {!f.required && <option value="">（なし）</option>}
                    {/* Collected data can hold a value that is not one of ours. */}
                    {text(f) && !(text(f) in f.options) && <option value={text(f)}>{text(f)}</option>}
                    {Object.entries(f.options).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
                  </select>
                ) : f.type === "long" ? (
                  <textarea rows={4} value={text(f)} onChange={(e) => set(f, e.target.value)} />
                ) : (
                  <input type={f.type === "list" ? "text" : f.type} value={text(f)}
                    min={f.type === "number" ? 0 : undefined} onChange={(e) => set(f, e.target.value)} />
                )}
                {f.hint && <span className="small muted">{f.hint}</span>}
              </label>
            )
          )}
        </fieldset>
      ))}

      <div className="edit-bar">
        <button type="submit" className="primary" disabled={!dirty || busy}>
          {busy ? "処理中…" : dirty ? `${Object.keys(changes).length}項目の変更を保存` : "変更なし"}
        </button>
        {dirty && <button type="button" className="fav" onClick={() => setTexts({})} disabled={busy}>変更を取り消す</button>}
        {undo && !dirty && (
          <button type="button" className="fav" disabled={busy} onClick={() => {
            if (window.confirm(undo.confirm)) run(() => unlock(kind, id), undo.done);
          }}>{undo.label}</button>
        )}
        {message && <span role="status" className={message.ok ? "saved" : "alert"}>{message.text}</span>}
      </div>
    </form>
  );
}
