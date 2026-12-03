import Link from "next/link";
import { getPortfolio } from "@/lib/wallet";

const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });

/** Paper balance, P/L since start and open-position count; links to the wallet page. */
export async function BalancePill() {
  const portfolio = await getPortfolio();
  if (!portfolio) return null;
  const { balance, changePct, positions } = portfolio;
  const up = changePct >= 0;
  return (
    <Link
      href="/wallet"
      className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-full border border-outline bg-surface-section px-3 py-1 font-label text-label-sm text-on-surface-variant"
    >
      <b className="font-semibold tabular-nums text-on-surface">{usd(balance)}</b>
      <span
        className={`rounded-full px-2 py-0.5 text-[12px] font-semibold tabular-nums ${
          up
            ? "bg-positive-container text-on-positive-container"
            : "bg-warning text-on-warning"
        }`}
      >
        {up ? "+" : ""}
        {changePct.toFixed(1)}%
      </span>
      <span className="hidden tabular-nums xl:inline">{positions.length} open</span>
    </Link>
  );
}
