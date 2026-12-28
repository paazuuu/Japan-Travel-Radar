import type { Metadata } from "next";
import type { ReactNode } from "react";

// The page itself runs in the browser, so its title is set here.
export const metadata: Metadata = {
  title: "地図",
  description: "関西の観光スポットと飲食店を地図で探せます。",
};

export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
