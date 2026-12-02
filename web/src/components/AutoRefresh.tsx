"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Reloads the server-rendered page every few seconds while it is mounted. */
export function AutoRefresh({ seconds }: { seconds: number }) {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => router.refresh(), seconds * 1000);
    return () => clearInterval(timer);
  }, [router, seconds]);
  return null;
}
