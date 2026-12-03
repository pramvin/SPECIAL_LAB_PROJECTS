import { LogoMark, LogoWordmark, MaskedAvatar } from "@/components/brand/Logo";
import { PROFILE } from "@/lib/data/profile";
import { BalancePill } from "./BalancePill";
import { LogoutButton } from "./LogoutButton";
import { NavList } from "./NavList";

export function DesktopHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-outline bg-surface">
      <div className="mx-auto flex h-14 w-full max-w-[1280px] items-center justify-between gap-3 px-5 lg:h-[60px] lg:px-6">
        <span className="lg:hidden">
          <LogoMark size={32} />
        </span>
        <span className="hidden lg:block">
          <LogoWordmark compact />
        </span>

        <div className="hidden lg:block">
          <NavList variant="top" />
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <BalancePill />
          <LogoutButton className="hidden sm:inline-flex" />
          <MaskedAvatar name={PROFILE.name} size={32} />
        </div>
      </div>
    </header>
  );
}
