import type { Metadata } from "next";
import type { ReactNode } from "react";

// The page itself runs in the browser, so its title is set here.
export const metadata: Metadata = {
  title: "アカウント",
  robots: { index: false },
};

export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
