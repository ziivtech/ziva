import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from "react";

/** Small shared building blocks so every screen looks and behaves the same. */

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" };

export function Button({ variant = "primary", className = "", ...props }: ButtonProps) {
  const look =
    variant === "primary"
      ? "bg-accent text-background hover:bg-accent/90 disabled:bg-accent/50"
      : "border border-border text-text hover:bg-border/40 disabled:text-text/50";
  return (
    <button
      className={`inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-semibold transition-colors disabled:cursor-not-allowed ${look} ${className}`}
      {...props}
    />
  );
}

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & { label: string; id: string };

export function TextField({ label, id, className = "", ...props }: TextFieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        className={`min-h-11 rounded-lg border border-border bg-background px-3 text-base text-text placeholder:text-text/40 ${className}`}
        {...props}
      />
    </div>
  );
}

type TextAreaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; id: string };

export function TextArea({ label, id, className = "", ...props }: TextAreaProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <textarea
        id={id}
        className={`min-h-24 rounded-lg border border-border bg-background px-3 py-2 text-base text-text placeholder:text-text/40 ${className}`}
        {...props}
      />
    </div>
  );
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-xl border border-border bg-panel p-6 ${className}`}>{children}</section>;
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="rounded-r-lg border-l-4 border-accent bg-background px-3 py-2 text-sm">
      {children}
    </p>
  );
}
