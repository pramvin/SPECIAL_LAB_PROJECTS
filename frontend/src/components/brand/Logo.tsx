import { Icon } from "@/components/ui/Icon";

/** PlanWise AI mark: black square, blue dashed circle, white trend line. */
export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 20 20"
      width={size}
      height={size}
      fill="none"
      role="img"
      aria-label="PlanWise AI"
      className="shrink-0"
    >
      <rect width="20" height="20" rx="5" fill="#1d1d1f" />
      <circle
        cx="10"
        cy="10"
        r="7.5"
        stroke="#0071e3"
        strokeWidth="1.5"
        strokeDasharray="2.5 2.5"
      />
      <path
        d="M5 12.5L8.5 9L11.2 11.2L15 6.8"
        stroke="#ffffff"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function LogoWordmark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark size={32} />
      <div className="flex min-w-0 flex-col">
        <span className="font-headline text-title-md tracking-tight text-on-surface">
          PlanWise AI
        </span>
        {!compact && (
          <span className="truncate font-body text-body-sm text-on-surface-variant">
            Consumer finance prototype
          </span>
        )}
      </div>
    </div>
  );
}

export function MaskedAvatar({
  name,
  size = 32,
}: {
  name: string;
  size?: number;
}) {
  const initials = name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("");
  return (
    <span
      aria-hidden
      className="flex shrink-0 items-center justify-center rounded-full bg-primary-container font-label text-label-sm text-on-primary-container"
      style={{ width: size, height: size }}
    >
      {initials}
    </span>
  );
}

export function IconLabel({
  icon,
  children,
  className = "",
}: {
  icon: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span className={`inline-flex items-center gap-1.5 ${className}`}>
      <Icon name={icon} className="text-body-sm" />
      <span>{children}</span>
    </span>
  );
}
