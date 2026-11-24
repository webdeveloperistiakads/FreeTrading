"use client";

/**
 * Navigation helpers. These used to wrap every route change in document.startViewTransition (the next-view-transitions package),
 * which makes the browser abort with "Transition was aborted because of timeout in DOM update" when a route takes more than
 * about 4 s (slow dev compiles, background tabs). Navigation no longer uses view transitions at all: Link is next/link,
 * useTransitionRouter is useRouter, and pages enter with a CSS fade-and-rise (see components/ui/page-template.tsx).
 * The names stay so the many import sites keep working.
 */
import NextLink from "next/link";
import { useRouter } from "next/navigation";
import { createElement, Fragment } from "react";

export function Link(props) {
  return createElement(NextLink, props);
}

export function ViewTransitions({ children }) {
  return createElement(Fragment, null, children);
}

export function useTransitionRouter() {
  return useRouter();
}
