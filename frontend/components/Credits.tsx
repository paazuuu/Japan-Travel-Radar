/** The credit that open licences such as CC BY ask for, given once per source. */
export function Credits({ of }: { of: { source_url?: string | null; license_note?: string | null }[] }) {
  // Records of one source link to different pages; any of them will do.
  const credits = new Map(of.filter((o) => o.source_url && o.license_note).map((o) => [o.license_note!, o.source_url!]));
  if (!credits.size) return null;
  return (
    <p className="credit">
      出典: {[...credits].map(([note, url], i) => <span key={note}>{i > 0 && "、"}<a className="link-inline" href={url} target="_blank" rel="noreferrer">{note.replace(/Creative Commons Attribution (\d\.\d) International/, "CC BY $1")}</a></span>)}
    </p>
  );
}
