import type { ButtonHTMLAttributes } from "react";
import { Icon } from "./Icon";

type Variant = "primary" | "secondary" | "ghost" | "subtle";
type Size = "sm" | "md";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-hover active:scale-[0.98]",
  secondary:
    "bg-surface-section text-on-surface hover:bg-outline/40 active:scale-[0.98]",
  ghost:
    "bg-transparent text-primary hover:bg-primary-container/60",
  subtle:
    "bg-primary-container text-on-primary-container hover:bg-primary-fixed-dim",
};

const SIZES: Record<Size, string> = {
  sm: "min-h-[36px] px-3 font-label text-label-md gap-1.5",
  md: "min-h-[44px] px-5 font-label text-label-lg gap-2",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  icon?: string;
  iconClassName?: string;
  trailingIcon?: string;
}

export function Button({
  variant = "primary",
  size = "md",
  icon,
  iconClassName = "",
  trailingIcon,
  className = "",
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center rounded-full transition-colors duration-[120ms] ease-out disabled:cursor-not-allowed disabled:opacity-40 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...rest}
    >
      {icon && <Icon name={icon} className={`text-[18px] ${iconClassName}`} />}
      {children}
      {trailingIcon && <Icon name={trailingIcon} className="text-[18px]" />}
    </button>
  );
}
