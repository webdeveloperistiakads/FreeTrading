/**
 * PUT a file straight to storage with a signed link. XMLHttpRequest because fetch cannot report
 * upload progress.
 */
import { ApiError } from "./client";

export interface SignedLink {
  upload_url: string;
  key: string;
  headers: Record<string, string>;
}

const failed = () => new ApiError("upload_failed", "The file could not be uploaded. Please try again.", 0);

export function putWithProgress(link: SignedLink, file: Blob, onProgress?: (percent: number) => void, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const cancelled = () => reject(new DOMException("Upload cancelled", "AbortError"));
    if (signal?.aborted) return cancelled();
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", link.upload_url);
    for (const [name, value] of Object.entries(link.headers)) xhr.setRequestHeader(name, value);
    // 100 is shown only once storage has answered
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress?.(Math.min(99, (e.loaded / e.total) * 100)); };
    xhr.onload = () => {
      if (xhr.status < 200 || xhr.status >= 300) return reject(failed());
      onProgress?.(100);
      resolve();
    };
    xhr.onerror = () => reject(failed());
    xhr.onabort = cancelled;
    signal?.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(file);
  });
}
