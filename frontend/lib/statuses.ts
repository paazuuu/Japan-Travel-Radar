export const STATUSES: Record<string, string> = { published: "公開", draft: "下書き", hidden: "非公開" };
export const statusLabel = (status: string) =>
  STATUSES[status] ?? (status === "removed" ? "配布元から削除" : status);
