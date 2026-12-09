import type { InputHTMLAttributes, SelectHTMLAttributes } from "react";

const FIELD =
  "h-12 w-full rounded-md border border-outline bg-surface px-4 font-body text-body-md text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20";

export function Field({
  label,
  required,
  hint,
  error,
  children,
  htmlFor,
}: {
  label: string;
  required?: boolean;
  hint?: string;
  error?: string;
  children: React.ReactNode;
  htmlFor?: string;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label
        htmlFor={htmlFor}
        className="flex items-center justify-between font-label text-label-md text-on-surface"
      >
        <span>{label}</span>
        {required && (
          <span className="font-label text-label-sm text-on-surface-variant">
            Required
          </span>
        )}
      </label>
      {children}
      {hint && !error && (
        <span className="font-body text-body-sm text-on-surface-variant">
          {hint}
        </span>
      )}
      {error && (
        <span className="font-body text-body-sm text-negative">{error}</span>
      )}
    </div>
  );
}

export function TextInput({
  invalid,
  className = "",
  ...rest
}: InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }) {
  return (
    <input
      aria-invalid={invalid || undefined}
      className={`${FIELD} ${invalid ? "border-negative focus:border-negative focus:ring-negative/20" : ""} ${className}`}
      {...rest}
    />
  );
}

export function SelectInput({
  invalid,
  className = "",
  children,
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean }) {
  return (
    <select
      aria-invalid={invalid || undefined}
      className={`${FIELD} appearance-none pr-10 ${invalid ? "border-negative" : ""} ${className}`}
      {...rest}
    >
      {children}
    </select>
  );
}
