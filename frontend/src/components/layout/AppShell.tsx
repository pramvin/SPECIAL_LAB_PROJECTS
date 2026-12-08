import { DesktopHeader } from "./Header";
import { MobileBottomNav } from "./MobileBottomNav";

/**
 * Responsive application shell.
 * Desktop: slim sticky top navigation + centered content.
 * Mobile: the same top bar plus a fixed bottom tab bar.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-surface">
      <DesktopHeader />
      <main className="scrollbar-quiet flex-1 pb-28 pt-8 lg:pb-16 lg:pt-12">
        <div className="mx-auto flex w-full max-w-[1280px] flex-col gap-8 px-5 lg:gap-12 lg:px-6">
          {children}
        </div>
      </main>
      <footer className="border-t border-outline bg-surface">
        <div className="mx-auto flex w-full max-w-[1280px] flex-col gap-3 px-5 py-6 pb-28 font-body text-body-sm text-on-surface-variant sm:flex-row sm:items-center sm:justify-between lg:px-6 lg:pb-6">
          <p>
            Simulated trading only. Not investment advice. No real orders or
            money are moved.
          </p>
          <p className="shrink-0 text-on-surface-variant">
            PlanWise AI · Consumer finance prototype
          </p>
        </div>
      </footer>
      <MobileBottomNav />
    </div>
  );
}
