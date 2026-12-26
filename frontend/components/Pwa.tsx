"use client";

import { useEffect } from "react";
import { NEEDS_SYNC } from "../lib/store";
import { sync } from "../lib/sync";

export function PwaRegister() {
  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        /* registration is best-effort */
      });
    }
  }, []);
  return null;
}

/** Syncs saved data with the account: on load, after a change, and back online. */
export function AccountSync() {
  useEffect(() => {
    const start = () => void sync();
    start();
    window.addEventListener(NEEDS_SYNC, start);
    window.addEventListener("online", start);
    return () => {
      window.removeEventListener(NEEDS_SYNC, start);
      window.removeEventListener("online", start);
    };
  }, []);
  return null;
}
