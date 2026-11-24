import { cn } from "@/lib/utils";

/** The one page container (width: var(--container), see globals.css). Same as the `container-page` utility. */
export function Container({ as: As = "div", className, ...rest }: { as?: "div" | "section" | "header" | "footer" | "nav" } & React.HTMLAttributes<HTMLElement>) {
  return <As className={cn("container-page", className)} {...rest} />;
}
