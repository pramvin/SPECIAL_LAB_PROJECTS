import { Card, CardHeader, SectionLabel } from "@/components/ui/Card";
import { ProvenanceBadge } from "@/components/ui/ProvenanceBadge";
import { formatCurrency } from "@/lib/format";
import type { SwingRange as Range } from "@/lib/recommendations";

function Side({
  label,
  percent,
  price,
}: {
  label: string;
  percent: string;
  price: number;
}) {
  return (
    <div className="flex-1 rounded-2xl bg-surface-container-low p-4">
      <SectionLabel>{label}</SectionLabel>
      <p className="mt-1 font-headline-sm text-headline-sm tabular-nums text-on-surface">
        {percent}
      </p>
      <p className="font-body-sm text-body-sm tabular-nums text-on-surface-variant">
        about {formatCurrency(price, { decimals: 2 })}
      </p>
    </div>
  );
}

/** Usual swing for the next trading days. A range, never a target or a direction. */
export function SwingRange({ range }: { range: Range }) {
  return (
    <Card as="section">
      <CardHeader
        title={`Usual swing, next ${range.days} trading days`}
        icon="swap_vert"
        badge={<ProvenanceBadge provenance="ai" label="Estimate" />}
        subtitle="How far this stock can normally move each way. Not a target, and not a forecast of up or down."
      />
      <div className="mt-4 flex gap-3">
        <Side label="Down to" percent={`-${range.down_pct}%`} price={range.low} />
        <Side label="Up to" percent={`+${range.up_pct}%`} price={range.high} />
      </div>
      <p className="mt-4 font-body-sm text-body-sm text-on-surface-variant">
        Each line is crossed in about 2 weeks out of 10, so bigger moves do
        happen. Worked out from daily prices up to {range.as_of} and the last{" "}
        {range.weeks} weeks of similar stocks.
      </p>
    </Card>
  );
}
