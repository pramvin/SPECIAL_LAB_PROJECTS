"use client";

import { useEffect, useState } from "react";
import { quoteTime } from "@/lib/format";
import type { Quote } from "@/lib/recommendations";

const REFRESH_MS = 60_000;

const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });

/**
 * Yahoo quote for one stock, re-read every minute while the tab is visible.
 * The feed is delayed, so it is always shown with the time of the quote.
 */
export function DelayedQuote({ ticker }: { ticker: string }) {
  const [quote, setQuote] = useState<Quote | null>(null);
  const [state, setState] = useState<"loading" | "ok" | "failed">("loading");

  useEffect(() => {
    let cancelled = false;
    let lastAsked = 0;
    const load = async () => {
      if (document.hidden) return;
      lastAsked = Date.now();
      try {
        const res = await fetch(
          `/api/quotes?tickers=${encodeURIComponent(ticker)}`,
          { cache: "no-store" },
        );
        if (!res.ok) throw new Error(`Request failed (${res.status})`);
        const body = (await res.json()) as { quotes: Record<string, Quote> };
        const next = Object.values(body.quotes)[0] ?? null;
        if (cancelled) return;
        if (next) setQuote(next);
        setState(next ? "ok" : "failed");
      } catch {
        if (!cancelled) setState("failed");
      }
    };
    // Switching tabs back and forth must not ask more than once a minute.
    const onVisible = () => {
      if (Date.now() - lastAsked >= REFRESH_MS) load();
    };
    load();
    const id = setInterval(load, REFRESH_MS);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [ticker]);

  return (
    <div className="mt-2 flex flex-col font-body text-body-sm text-on-surface-variant md:items-end">
      {quote ? (
        <>
          <span className="tabular-nums">
            Delayed quote{" "}
            <b className="font-semibold text-on-surface">{usd(quote.price)}</b>{" "}
            · {quoteTime(quote.quote_time)}
          </span>
          <span>
            {state === "failed"
              ? "Update failed. Showing the last quote received."
              : "Yahoo Finance, usually about 15 min behind. Checked every minute."}
          </span>
        </>
      ) : (
        <span>
          {state === "loading"
            ? "Loading delayed quote…"
            : "Delayed quote not available right now."}
        </span>
      )}
    </div>
  );
}
