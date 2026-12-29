/** The ZIIV Technologies mark, in the colours the company site uses on dark backgrounds. */
export function ZiivMark({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 100 100" className={className} aria-hidden focusable="false">
      <g transform="translate(50 50) scale(0.68) rotate(-45) translate(-50 -50)">
        <path d="M25 0H85A14 14 0 0 1 99 14V16A14 14 0 0 1 85 30H25A14 14 0 0 1 11 16V14A14 14 0 0 1 25 0Z" fill="#B4E2C8" />
        <path d="M80 36H93A7 7 0 0 1 100 43V87A11 11 0 0 1 89 98H84A11 11 0 0 1 73 87V43A7 7 0 0 1 80 36Z" fill="#2FA172" />
        <path d="M35.5 52a15.5 15.5 0 1 0 31 0a15.5 15.5 0 1 0 -31 0Z" fill="#5E9C7E" />
        <path d="M13 73H60A7 7 0 0 1 67 80V93A7 7 0 0 1 60 100H13A12 12 0 0 1 1 88V85A12 12 0 0 1 13 73Z" fill="#5E9C7E" />
        <path d="M6 36H23A6 6 0 0 1 29 42V61A6 6 0 0 1 23 67H6A6 6 0 0 1 0 61V42A6 6 0 0 1 6 36Z" fill="#F1F2F3" />
      </g>
    </svg>
  );
}

/** The mark with the company's name, as the site's header shows it. */
export function ZiivLogo({ product }: { product?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <ZiivMark className="size-9 shrink-0" />
      <span className="flex flex-col leading-none">
        <span className="text-base font-bold tracking-[0.18em]">{product ?? "ZIIV"}</span>
        <span className="mt-1 text-[10px] uppercase tracking-[0.22em] text-text/60">ZIIV Technologies</span>
      </span>
    </span>
  );
}
