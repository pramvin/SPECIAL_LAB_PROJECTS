import Link from "next/link";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Icon } from "@/components/ui/Icon";
import { ProvenanceBadge } from "@/components/ui/ProvenanceBadge";
import { quoteTime } from "@/lib/format";
import { TradeRow, WatchButton } from "./CardActions";
import { LatestNews } from "./LatestNews";
import { SentimentBadge } from "./SentimentBadge";
import { DataStatus as DataStatusBar } from "./DataStatus";
import { MarketMood } from "./MarketMood";
import type { Portfolio } from "@/lib/wallet";
import {
  HORIZONS,
  type Horizon,
  type LatestNews as LatestNewsData,
  type Quote,
  type Recommendation,
  type DataStatus as DataStatusData,
  type MarketRegime,
} from "@/lib/recommendations";

const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });

const SECTOR_LABEL: Record<string, string> = {
  tech: "Technology",
  communication: "Communication",
  healthcare: "Healthcare",
  finance: "Finance",
  energy: "Energy",
  consumer_discretionary: "Consumer Discretionary",
  consumer_staples: "Consumer Staples",
  industrials: "Industrials",
  materials: "Materials",
  real_estate: "Real Estate",
  utilities: "Utilities",
};

function Level({
  label,
  value,
  hint,
  note,
}: {
  label: string;
  value: string;
  hint?: string;
  note?: string;
}) {
  return (
    <div className="flex flex-col gap-1 rounded-lg bg-surface-section px-4 py-3">
      <span className="flex items-center gap-1 font-body text-body-sm text-on-surface-variant">
        {label}
        {hint && (
          <span title={hint} aria-label={hint} className="inline-flex">
            <Icon name="schedule" className="text-[14px]" />
          </span>
        )}
      </span>
      <span className="font-title text-title-md tabular-nums text-on-surface">
        {value}
      </span>
      {note && (
        <span className="text-[12px] text-on-surface-variant">{note}</span>
      )}
    </div>
  );
}

function IdeaCard({
  r,
  rank,
  horizon,
  quote,
  portfolio,
  watching,
}: {
  r: Recommendation;
  rank: number;
  horizon: Horizon;
  quote?: Quote | null;
  portfolio: Portfolio | null;
  watching: boolean;
}) {
  const trade = portfolio !== null && !r.is_example;
  const headlines = r.news.slice(0, 3);

  return (
    <Card as="article" className="flex flex-col gap-5">
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div className="flex items-start gap-4">
          <span className="rounded-full bg-surface-section px-2.5 py-1 font-mono text-mono-xs tabular-nums text-on-surface-variant">
            #{rank}
          </span>
          <div className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="font-headline text-headline-sm text-on-surface">
                <Link
                  href={`/stock/${r.ticker}?h=${horizon}`}
                  className="underline-offset-4 hover:text-primary hover:underline"
                >
                  {r.ticker}
                </Link>
              </h2>
              {r.bigmove_p !== null && (
                <Badge tone="neutral" icon="bolt">
                  Big-move chance {Math.round(r.bigmove_p * 100)}%
                </Badge>
              )}
              {r.matches_interest && <Badge tone="info">Your sector</Badge>}
            </div>
            <p className="font-body text-body-md text-on-surface-variant">
              {r.name} · {SECTOR_LABEL[r.sector] ?? r.sector}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-3 md:flex-col md:items-end">
          <span className="font-title text-title-md tabular-nums text-on-surface">
            Score {r.score}
          </span>
          <div className="flex flex-wrap items-center gap-2 md:justify-end">
            {trade && <WatchButton ticker={r.ticker} watching={watching} />}
            {r.is_example && <ProvenanceBadge provenance="example" />}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Level
          label="Current price"
          value={quote ? usd(quote.price) : "—"}
          hint="Nearly real-time: Yahoo Finance quote, can be a few minutes behind"
          note={quote ? quoteTime(quote.quote_time) : "Unavailable"}
        />
        <Level label="Entry" value={usd(r.entry)} />
      </div>

      <div className="flex flex-col gap-2 font-body text-body-sm text-on-surface-variant">
        {r.bigmove_p !== null && (
          <p>
            Big-move chance is the chance of moving more than most S&amp;P 500
            stocks over the next 5 trading days, up or down (typical 20%). Not a
            direction forecast.
          </p>
        )}
        {!r.is_example && (
          <p>
            Entry is the {r.as_of ?? "latest"} daily close (Yahoo Finance), not
            a live price.
          </p>
        )}
      </div>

      {headlines.length > 0 && (
        <div className="flex flex-col gap-2 border-t border-outline pt-4">
          <span className="font-body text-body-sm font-medium text-on-surface-variant">
            Latest news
          </span>
          <ul className="flex flex-col gap-2">
            {headlines.map((n) => (
              <li
                key={n.url || n.title}
                className="flex flex-wrap items-center gap-2 font-body text-body-sm"
              >
                <SentimentBadge sentiment={n.sentiment} />
                {n.url ? (
                  <a
                    href={n.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="min-w-0 text-on-surface underline-offset-2 hover:underline"
                  >
                    {n.title}
                  </a>
                ) : (
                  <span className="min-w-0 text-on-surface">{n.title}</span>
                )}
                <span className="text-on-surface-variant">{n.source}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {trade && (
        <TradeRow
          ticker={r.ticker}
          entry={r.entry}
          balance={portfolio.balance}
          position={
            portfolio.positions.find((p) => p.ticker === r.ticker) ?? null
          }
          livePrice={quote?.price ?? null}
        />
      )}
    </Card>
  );
}

export function IdeasView({
  horizon,
  items,
  latestNews,
  quotes,
  dataStatus,
  marketRegime,
  portfolio,
  watchlist,
}: {
  horizon: Horizon;
  items: Recommendation[] | null;
  latestNews: LatestNewsData | null;
  quotes: Record<string, Quote>;
  dataStatus: DataStatusData | null;
  marketRegime: MarketRegime | null;
  portfolio: Portfolio | null;
  watchlist: Set<string>;
}) {
  const hasExampleData = items?.some((r) => r.is_example) ?? false;
  const asOf = items?.[0]?.as_of ?? null;

  return (
    <div className="flex flex-col gap-10 lg:gap-12">
      <header className="flex flex-col gap-6">
        <DataStatusBar status={dataStatus} />
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
          <div className="flex max-w-2xl flex-col gap-3">
            <h1 className="font-display text-display-lg-mobile text-on-surface sm:text-display-lg">
              Trade ideas
            </h1>
            <p className="font-body text-body-lg text-on-surface-variant">
              S&amp;P 500 stocks, buy-only, ranked for your holding period and
              risk profile. Open a ticker for the news, chart, and analysis.
            </p>
          </div>
          <nav
            aria-label="Holding period"
            className="inline-flex shrink-0 flex-wrap items-center gap-1 rounded-full border border-outline bg-surface-section p-1"
          >
            {HORIZONS.map((h) => (
              <Link
                key={h.value}
                href={`/?h=${h.value}`}
                aria-current={h.value === horizon ? "page" : undefined}
                className={`inline-flex min-h-[40px] items-center rounded-full px-4 font-label text-label-md transition-colors ${
                  h.value === horizon
                    ? "border border-outline bg-surface text-on-surface"
                    : "text-on-surface-variant hover:text-on-surface"
                }`}
              >
                {h.label}
              </Link>
            ))}
          </nav>
        </div>
        <MarketMood regime={marketRegime} />
      </header>

      {hasExampleData && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg bg-surface-section px-5 py-4">
          <ProvenanceBadge provenance="example" label="Example Data" />
          <p className="font-body text-body-sm text-on-surface-variant">
            Prices, scores, and position sizes are placeholders until the live
            pipeline is connected. Headlines are real; sentiment labels are
            model guesses. This is not investment advice.
          </p>
        </div>
      )}

      {items && items.length > 0 && !hasExampleData && (
        <p className="font-body text-body-sm text-on-surface-variant">
          Based on daily closing prices as of {asOf ?? "the latest available date"}.
          Latest quotes are delayed and may differ from the entry price. Not
          investment advice.
        </p>
      )}

      {items === null && (
        <p className="font-body text-body-md text-negative">
          Could not load trade ideas. Is the backend running?
        </p>
      )}
      {items?.length === 0 && (
        <p className="font-body text-body-md text-on-surface-variant">
          No ideas for this holding period right now.
        </p>
      )}

      {items && items.length > 0 && (
        <section className="flex flex-col gap-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 className="font-headline text-headline-md text-on-surface">
              Top ranked for {HORIZONS.find((h) => h.value === horizon)?.label}
            </h2>
            <span className="font-body text-body-sm text-on-surface-variant">
              {items.length} {items.length === 1 ? "idea" : "ideas"}
            </span>
          </div>
          <div className="flex flex-col gap-6">
            {items.map((r, i) => (
              <IdeaCard
                key={r.ticker}
                r={r}
                rank={i + 1}
                horizon={horizon}
                quote={quotes[r.ticker] ?? null}
                portfolio={portfolio}
                watching={watchlist.has(r.ticker)}
              />
            ))}
          </div>
        </section>
      )}

      <LatestNews initial={latestNews} />
    </div>
  );
}
