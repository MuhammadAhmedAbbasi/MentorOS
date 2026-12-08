import Link from "next/link";

export function Brand({ light = false }: { light?: boolean }) {
  return (
    <Link
      href="/"
      aria-label="MentorOS home"
      className={`brand ${light ? "brand-light" : ""}`}
    >
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 28 28" fill="none">
          <path
            d="M5 21V6l9 8 9-8v15M5 6l9 8v10l9-8"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      <span>
        Mentor<span className="brand-os">OS</span>
      </span>
    </Link>
  );
}
