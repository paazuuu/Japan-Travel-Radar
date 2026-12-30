"use client";

import { useRef, useState } from "react";

/** The checkup as text, to paste when asking for help. */
export default function CopyReport({ text }: { text: string }) {
  const box = useRef<HTMLTextAreaElement>(null);
  const [done, setDone] = useState<string | null>(null);

  async function copy() {
    box.current?.select();
    try {
      await navigator.clipboard.writeText(text);
      setDone("コピーしました");
    } catch {
      // Browsers only allow this on https and localhost.
      setDone("文章を選択しました。Ctrl+C（Mac は ⌘C）でコピーしてください");
    }
  }

  return (
    <details className="report">
      <summary>相談用の文章を見る</summary>
      <textarea ref={box} readOnly value={text} rows={10} aria-label="点検結果の文章" />
      <p>
        <button type="button" className="fav" onClick={copy}>文章をコピー</button>{" "}
        <span role="status">{done}</span>
      </p>
      <p className="muted">パスワードや鍵、利用者の情報は入っていません。</p>
    </details>
  );
}
