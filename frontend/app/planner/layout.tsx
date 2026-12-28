import type { Metadata } from "next";
import type { ReactNode } from "react";

// The page itself runs in the browser, so its title is set here.
export const metadata: Metadata = {
  title: "旅プランを作る",
  description: "出発地・日数・予算を入れると、時間と予算に合う回り方を組み立てます。",
};

export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
