import JsBarcode from "jsbarcode";

/**
 * Code128 bars for `text` as a list of [x, width] module runs, using jsbarcode's encoder (no DOM needed, so it works on the
 * server, in the browser and in the PDF). `modules` is the total width in modules.
 */
export function code128(text: string): { bars: [number, number][]; modules: number } {
  const target: { encodings?: { data: string }[] } = {};
  // jsbarcode fills `encodings` on a plain object target
  JsBarcode(target, text, { format: "CODE128" });
  const data = (target.encodings ?? []).map((e) => e.data).join("");
  const bars: [number, number][] = [];
  let i = 0;
  while (i < data.length) {
    if (data[i] === "1") {
      let j = i;
      while (data[j] === "1") j++;
      bars.push([i, j - i]);
      i = j;
    } else i++;
  }
  return { bars, modules: data.length };
}
