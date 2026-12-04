import { NavList } from "./NavList";

export function MobileBottomNav() {
  return (
    <div className="fixed inset-x-0 bottom-0 z-30 h-16 border-t border-outline bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden">
      <NavList variant="bottom" />
    </div>
  );
}
