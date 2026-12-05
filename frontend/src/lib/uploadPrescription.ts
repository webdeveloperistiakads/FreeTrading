import type { components } from "@/lib/api/schema";
import { api } from "@/lib/api/client";
import { send } from "@/lib/api/cart";
import { putWithProgress } from "@/lib/api/upload";

type ContentType = components["schemas"]["UploadIn"]["content_type"];

/**
 * Uploads one prescription page to private storage and reports progress (0 to 100). Resolves with the
 * file's key, which is then sent with the patient's name (see lib/api/pharmacy.ts).
 */
export async function uploadPrescription(file: File, onProgress: (percent: number) => void, signal?: AbortSignal): Promise<string> {
  const link = await send(() => api.POST("/api/v1/prescriptions/upload-url", { body: { content_type: file.type as ContentType, size_bytes: file.size } }));
  await putWithProgress(link, file, onProgress, signal);
  return link.key;
}
