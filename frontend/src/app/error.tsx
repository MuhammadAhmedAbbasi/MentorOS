"use client";
import Link from "next/link";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main id="main" className="live-gate">
      <h1>This page could not be displayed.</h1>
      <p>
        Your saved learning records remain with MentorOS. Try loading the page
        again.
      </p>
      <button className="button button-blue" onClick={reset}>
        Try again
      </button>
      <Link href="/">Return home</Link>
    </main>
  );
}
