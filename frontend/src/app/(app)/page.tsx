import { IdeasView } from "@/components/ideas/IdeasView";
import {
  getDataStatus,
  getLatestNews,
  getMarketRegime,
  getQuotes,
  getRecommendations,
  type Horizon,
} from "@/lib/recommendations";
import { getWatchlist } from "@/lib/watchlist";
import { getPortfolio } from "@/lib/wallet";

const VALID: Horizon[] = ["1w", "1m", "3m"];

export default async function IdeasPage({
  searchParams,
}: {
  searchParams: Promise<{ h?: string }>;
}) {
  const { h } = await searchParams;
  const horizon: Horizon = VALID.includes(h as Horizon) ? (h as Horizon) : "1w";
  const [items, latestNews, dataStatus, marketRegime] = await Promise.all([
    getRecommendations(horizon),
    getLatestNews(10),
    getDataStatus(),
    getMarketRegime(),
  ]);
  const quotes = await getQuotes((items ?? []).map((r) => r.ticker));
  const [portfolio, watchlist] = await Promise.all([
    getPortfolio(),
    getWatchlist(),
  ]);
  return (
    <IdeasView
      horizon={horizon}
      items={items}
      latestNews={latestNews}
      quotes={quotes}
      dataStatus={dataStatus}
      marketRegime={marketRegime}
      portfolio={portfolio}
      watchlist={new Set((watchlist ?? []).map((w) => w.ticker))}
    />
  );
}
