"use client";

import { useEffect, useState } from "react";
import type { Facet } from "../lib/api";

export type Option = [value: string, label: string];

/** Choices from the server, labelled and with how many spots each one has. */
export const facetOptions = (facets: Facet[] | undefined, labels: Record<string, string> = {}): Option[] =>
  (facets ?? []).map((f) => [f.value, `${labels[f.value] ?? f.label}（${f.count}）`]);

export function FilterSelect({ label, name, value, options, all = "すべて", onChange }: {
  label: string; name: string; value: string; options: Option[]; all?: string;
  onChange: (value: string) => void;
}) {
  // The page is visible before its script runs. A choice made in between would
  // show in the box but do nothing, so the box waits for the script.
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return (
    <label className="filter">
      <span>{label}</span>
      <select name={name} value={value} disabled={!ready} onChange={(e) => onChange(e.target.value)}>
        <option value="">{all}</option>
        {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select>
    </label>
  );
}
