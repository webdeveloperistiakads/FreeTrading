"use client";

import { useEffect, useId, useRef, useState } from "react";
import { CaretLeft, CaretRight, ImageSquare, X } from "@phosphor-icons/react";
import { Field, type FieldProps } from "./Field";

export interface SavedPhoto {
  id: string;
  url: string;
}

export interface PhotoGridProps extends FieldProps {
  /** Already stored on the server, in their order. They can be removed, and moved when `onMoveSaved` is given. */
  saved?: SavedPhoto[];
  onRemoveSaved?: (id: string) => void;
  /** Move the saved photo at `from` to place `to` (the server keeps the new order). */
  onMoveSaved?: (from: number, to: number) => void;
  /** Chosen but not sent yet, in the order they will be sent. */
  files: File[];
  onChange: (files: File[]) => void;
  max?: number;
  /** Why a chosen picture cannot be used, or null. */
  check: (file: File, width: number) => string | null;
  disabled?: boolean;
}

const widthOf = async (file: File): Promise<number> => {
  try {
    const bitmap = await createImageBitmap(file);
    const { width } = bitmap;
    bitmap.close();
    return width;
  } catch {
    return 0;
  }
};

const reorder = (list: File[], from: number, to: number) => {
  const next = [...list];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
};

function Preview({ file }: { file: File }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    const made = URL.createObjectURL(file);
    setUrl(made);
    return () => URL.revokeObjectURL(made);
  }, [file]);
  // eslint-disable-next-line @next/next/no-img-element
  return url ? <img src={url} alt={file.name} className="size-full object-cover" draggable={false} /> : null;
}

const BUTTON = "grid size-11 place-items-center rounded-full bg-surface/90 text-ink shadow disabled:opacity-40";

/** Several photos: drop or browse, the first one marked as the cover, new ones reordered by drag or by the arrows. */
export function PhotoGrid({ saved = [], onRemoveSaved, onMoveSaved, files, onChange, max = 8, check, disabled, label, optional, required, hint, error }: PhotoGridProps) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [problem, setProblem] = useState("");
  const dragged = useRef<number | null>(null);
  /** Which saved photo is being dragged. */
  const draggedSaved = useRef<number | null>(null);
  const room = max - saved.length - files.length;

  const add = async (picked: FileList | null) => {
    if (!picked || disabled) return;
    const good: File[] = [];
    let wrong = "";
    for (const file of Array.from(picked)) {
      const why = check(file, await widthOf(file));
      if (why) wrong = why;
      else if (good.length < room) good.push(file);
      else wrong = `Only ${max} photos for one product`;
    }
    setProblem(wrong);
    if (good.length) onChange([...files, ...good]);
    if (input.current) input.current.value = "";
  };

  return (
    <Field id={id} label={label} optional={optional} required={required} hint={hint} error={problem || error}>
      <div className="grid gap-3">
        {(saved.length > 0 || files.length > 0) && (
          <ol className="grid grid-cols-[repeat(auto-fill,minmax(7.5rem,1fr))] gap-3">
            {saved.map((photo, i) => (
              <li
                key={photo.id}
                draggable={Boolean(onMoveSaved) && !disabled && saved.length > 1}
                onDragStart={(e) => { draggedSaved.current = i; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); }}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => { e.preventDefault(); const from = draggedSaved.current; draggedSaved.current = null; if (from !== null && from !== i) onMoveSaved?.(from, i); }}
                onDragEnd={() => (draggedSaved.current = null)}
                className={`relative aspect-square overflow-hidden rounded-card border border-line bg-page ${onMoveSaved && saved.length > 1 ? "cursor-grab" : ""}`}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={photo.url} alt={`Photo ${i + 1}`} className="size-full object-cover" draggable={false} />
                {i === 0 && <span data-cover className="absolute left-1.5 top-1.5 rounded-full bg-strong px-2 py-0.5 text-xs font-bold text-white">Cover</span>}
                {onRemoveSaved && (
                  <button type="button" className={`${BUTTON} absolute right-1 top-1`} aria-label={`Remove photo ${i + 1}`} disabled={disabled} onClick={() => onRemoveSaved(photo.id)}><X size="1rem" aria-hidden="true" /></button>
                )}
                {onMoveSaved && saved.length > 1 && (
                  <span className="absolute inset-x-1 bottom-1 flex justify-between">
                    <button type="button" className={BUTTON} aria-label={`Move photo ${i + 1} earlier`} disabled={disabled || i === 0} onClick={() => onMoveSaved(i, i - 1)}><CaretLeft size="1rem" aria-hidden="true" /></button>
                    <button type="button" className={BUTTON} aria-label={`Move photo ${i + 1} later`} disabled={disabled || i === saved.length - 1} onClick={() => onMoveSaved(i, i + 1)}><CaretRight size="1rem" aria-hidden="true" /></button>
                  </span>
                )}
              </li>
            ))}
            {files.map((file, i) => {
              const number = saved.length + i + 1;
              return (
                <li
                  key={`${file.name}-${file.size}-${file.lastModified}-${i}`}
                  draggable={!disabled}
                  onDragStart={(e) => { dragged.current = i; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); }}
                  onDragOver={(e) => e.preventDefault() /* a dropped file must not replace the page */}
                  onDrop={(e) => { e.preventDefault(); if (dragged.current !== null) onChange(reorder(files, dragged.current, i)); dragged.current = null; }}
                  onDragEnd={() => (dragged.current = null)}
                  className="relative aspect-square cursor-grab overflow-hidden rounded-card border border-dashed border-brand bg-page"
                >
                  <Preview file={file} />
                  {number === 1 && <span data-cover className="absolute left-1.5 top-1.5 rounded-full bg-strong px-2 py-0.5 text-xs font-bold text-white">Cover</span>}
                  <button type="button" className={`${BUTTON} absolute right-1 top-1`} aria-label={`Remove photo ${number}`} disabled={disabled} onClick={() => onChange(files.filter((_, j) => j !== i))}><X size="1rem" aria-hidden="true" /></button>
                  {files.length > 1 && (
                    <span className="absolute inset-x-1 bottom-1 flex justify-between">
                      <button type="button" className={BUTTON} aria-label={`Move photo ${number} earlier`} disabled={disabled || i === 0} onClick={() => onChange(reorder(files, i, i - 1))}><CaretLeft size="1rem" aria-hidden="true" /></button>
                      <button type="button" className={BUTTON} aria-label={`Move photo ${number} later`} disabled={disabled || i === files.length - 1} onClick={() => onChange(reorder(files, i, i + 1))}><CaretRight size="1rem" aria-hidden="true" /></button>
                    </span>
                  )}
                </li>
              );
            })}
          </ol>
        )}
        {room > 0 && (
          <button
            type="button"
            id={id}
            className="ff-drop"
            data-over={over || undefined}
            disabled={disabled}
            onClick={() => input.current?.click()}
            onDragOver={(e) => { if (dragged.current === null) { e.preventDefault(); setOver(true); } }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); void add(e.dataTransfer.files); }}
          >
            <span className="ff-drop-ico"><ImageSquare size="1.4rem" aria-hidden="true" /></span>
            <span><span className="ff-drop-t block">Drop photos here or browse</span><span className="ff-drop-s block">JPG, PNG or WEBP · at least 800 px wide · up to 5 MB · {room} more</span></span>
            <span className="ff-drop-btn">Browse</span>
          </button>
        )}
        <input ref={input} type="file" multiple accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => void add(e.target.files)} />
      </div>
    </Field>
  );
}
