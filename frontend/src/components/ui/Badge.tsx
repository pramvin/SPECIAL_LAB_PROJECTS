import { Icon } from "./Icon";

type Tone = "neutral" | "success" | "info" | "warning" | "danger";

const TONES: Record<Tone, string> = {
  neutral:
    "bg-surface-section text-on-surface-variant border-outline",
  success:
    "bg-positive-container text-on-positive-container border-positive-container",
  info: "bg-primary-container text-on-primary-container border-primary-container",
  warning: "bg-warning text-on-warning border-warning",
  danger: "bg-warning text-on-warning border-warning",
};

export function Badge({
  children,
  tone = "neutral",
  icon,
  className = "",
}: {
  children: React.ReactNode;
  tone?: Tone;
  icon?: string;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-label text-label-sm ${TONES[tone]} ${className}`}
    >
      {icon && <Icon name={icon} className="text-[13px]" />}
      {children}
    </span>
  );
}
