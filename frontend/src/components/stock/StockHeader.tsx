import Link from "next/link";
import { Icon } from "@/components/ui/Icon";
import { DelayedQuote } from "@/components/stock/DelayedQuote";

const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });

/** The backend sends null when a stock has no stored price bars yet. */



export function StockHeader({
  ticker,
  name,
  price,
  change,
  changePct,
  asOf,
}: {
  ticker: string;
  name: string;
  price: number | null;
  change: number | null;
  changePct: number | null;
  asOf: string | null;
}) {
  const up = (changePct ?? 0) >= 0;
  return (
    <header className="flex flex-col gap-5">
      <Link
        href="/"
        className="inline-flex w-fit items-center gap-1 font-body text-body-sm font-medium text-on-surface-variant hover:text-primary"
      >
        <Icon name="arrow_back" className="text-[16px]" />
        All ideas
      </Link>

      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div className="flex flex-col gap-1">
          <h1 className="font-display text-display-lg-mobile text-on-surface sm:text-display-lg">
            {ticker}
          </h1>
          <p className="font-body-lg text-body-lg text-on-surface-variant">
            {name}
          </p>
        </div>
        <div className="flex flex-col md:items-end">
          <span className="font-metric-xl text-metric-xl tabular-nums text-on-surface">
            {price === null ? "No price yet" : usd(price)}
          </span>
          {change !== null && changePct !== null && (
            <span
              className={`font-body text-body-md font-semibold tabular-nums ${
                up ? "text-on-positive-container" : "text-negative"
              }`}
            >
              {up ? "+" : "−"}
              {usd(Math.abs(change))} ({up ? "+" : "−"}
              {Math.abs(changePct).toFixed(2)}%)
            </span>
          )}
          {asOf && (
            <span className="text-[12.5px] text-on-surface-variant">
              Last close {asOf} · not a live price
            </span>
          )}
          <DelayedQuote key={ticker} ticker={ticker} />
        </div>
      </div>

      <nav aria-label="Analysis horizon" className="flex flex-wrap items-center gap-2">
        <Link
          href={`/stock/${encodeURIComponent(ticker)}?h=1w`}
          aria-current="page"
          className="rounded-full border border-outline bg-surface px-5 py-2.5 font-label text-label-md text-on-surface transition-colors"
        >
          1 week
        </Link>
        <span className="font-body text-body-sm text-on-surface-variant">
          Analysis currently covers the 1-week horizon.
        </span>
      </nav>
    </header>
  );
}
