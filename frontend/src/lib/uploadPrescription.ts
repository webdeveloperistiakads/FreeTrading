/**
 * Uploads one prescription page and reports progress (0 to 100).
 *
 * Phase 1 (now, no backend): a realistic simulated upload. Every 120 ms it adds 3 to 10 points under 70 %, 1 to 4 points from
 * 70 to 92 %, and 0.4 to 1.9 points after that, so it slows down near the end (about 2.5 to 4 s in total). It stops at exactly 100,
 * waits 250 ms, then resolves. A file whose name contains "fail" stops at about 60 % and rejects, to try the error state.
 *
 * Phase 3 (later): the same signature with XMLHttpRequest and xhr.upload.onprogress (fetch cannot report upload progress):
 *   percent = loaded / total * 100, and signal -> xhr.abort(). The component does not change.
 */
export function uploadPrescription(file: File, onProgress: (percent: number) => void, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    let p = 0;
    let timer = 0;
    let done = 0;
    const clear = () => { window.clearInterval(timer); window.clearTimeout(done); };
    const abort = () => { clear(); reject(new DOMException("Upload cancelled", "AbortError")); };
    if (signal?.aborted) return abort();
    signal?.addEventListener("abort", abort, { once: true });
    const rnd = (a: number, b: number) => a + Math.random() * (b - a);
    const willFail = /fail/i.test(file.name);
    timer = window.setInterval(() => {
      p += p < 70 ? rnd(3, 10) : p < 92 ? rnd(1, 4) : rnd(0.4, 1.9);
      if (willFail && p >= 60) { clear(); reject(new Error("network")); return; }
      if (p >= 100) {
        p = 100;
        window.clearInterval(timer);
        onProgress(100);
        done = window.setTimeout(() => { signal?.removeEventListener("abort", abort); resolve(); }, 250);
        return;
      }
      onProgress(p);
    }, 120);
  });
}
