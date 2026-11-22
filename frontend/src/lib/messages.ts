import en from "@/messages/en.json";

export const t = en;

/** Replace {tokens} in a message. No locale routing: the site is English only. */
export function fmt(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k] ?? ""));
}
