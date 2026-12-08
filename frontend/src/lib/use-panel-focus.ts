"use client";
import { useEffect, type RefObject } from "react";

/** Keyboard modal behavior applies only while a responsive panel overlays the page. */
export function usePanelFocus(
  ref: RefObject<HTMLElement | null>,
  open: boolean,
  query: string,
  close: () => void,
) {
  useEffect(() => {
    const media = window.matchMedia(query);
    media.addEventListener("change", close);
    return () => media.removeEventListener("change", close);
  }, [query, close]);
  useEffect(() => {
    if (!open || !window.matchMedia(query).matches || !ref.current) return;
    const panel = ref.current;
    const previous =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
    const overflow = document.body.style.overflow;
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-modal", "true");
    panel.setAttribute("tabindex", "-1");
    document.body.style.overflow = "hidden";
    const controls = () =>
      Array.from(
        panel.querySelectorAll<HTMLElement>(
          'a[href],button:not([disabled]),input,textarea,[tabindex="0"]',
        ),
      ).filter((el) => el.getClientRects().length > 0);
    (controls()[0] ?? panel).focus();
    const keydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
      }
      if (event.key !== "Tab") return;
      const items = controls();
      const first = items[0] ?? panel;
      const last = items.at(-1) ?? panel;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    const focusin = (event: FocusEvent) => {
      if (!panel.contains(event.target as Node))
        (controls()[0] ?? panel).focus();
    };
    document.addEventListener("keydown", keydown);
    document.addEventListener("focusin", focusin);
    return () => {
      document.removeEventListener("keydown", keydown);
      document.removeEventListener("focusin", focusin);
      panel.removeAttribute("role");
      panel.removeAttribute("aria-modal");
      panel.removeAttribute("tabindex");
      document.body.style.overflow = overflow;
      previous?.focus();
    };
  }, [ref, open, query, close]);
}
