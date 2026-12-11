import { Badge } from "@/components/ui/Badge";
import type { MarketRegime } from "@/lib/recommendations";

const pct = (x: number) => `${Math.round(x * 100)}%`;

/**
 * One line under the page title: is the market calm or volatile? It describes how hard the
 * S&P 500 has been swinging, never which way it will go. Hidden when the backend has no data.
 */
export function MarketMood({ regime }: { regime: MarketRegime | null }) {
  if (!regime) return null;
  const volatile = regime.label === "volatile";
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 font-body-sm text-body-sm text-on-surface-variant">
      <Badge
        tone={volatile ? "warning" : "success"}
        icon={volatile ? "bolt" : "waves"}
      >
        Market mood: {volatile ? "Volatile" : "Calm"}
      </Badge>
      <span>
        The S&amp;P 500 has swung about{" "}
        <span className="tabular-nums text-on-surface">{pct(regime.vol20)}</span>{" "}
        a year over the last 20 trading days (usually about{" "}
        {pct(regime.typical)}). This shows how choppy the market is, not which
        way it will go.
      </span>
      <span className="text-on-surface-variant/70">
        {regime.source} · as of {regime.as_of}
      </span>
    </div>
  );
}
