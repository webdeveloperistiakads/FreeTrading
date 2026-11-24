"use client";

import { forwardRef, useImperativeHandle, useRef } from "react";
import type * as THREE from "three";
import { fragmentShader, vertexShader } from "@/components/ai/paperShaders";

export interface PaperRect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface PaperHandle {
  /** Start downloading three.js (called on launcher hover so the first open has no delay). */
  preload: () => void;
  /**
   * Build the scene off-screen: the snapshot as a plane at `rect`, bent to `crumple` (0 flat, 1 ball).
   * The canvas stays invisible and nothing renders continuously until show() is called, so this can safely run
   * ahead of time (on hover) and keep the heavy work (texture upload, shader compile) off the animation.
   */
  prepare: (opts: { rect: PaperRect; snapshot: string; crumple: number }) => Promise<void>;
  /** Make the prepared canvas visible and start rendering. */
  show: () => void;
  isPrepared: () => boolean;
  setCrumple: (v: number) => void;
  setFade: (v: number) => void;
  /** Squash / stretch the mesh (impact). */
  setSquash: (sx: number, sy: number) => void;
  /** Move the ball's centre to screen coordinates and scale it (return flight). */
  moveTo: (x: number, y: number, scale: number) => void;
  setOpacity: (v: number) => void;
  /** Dispose geometry, texture, material and renderer and remove the canvas. */
  end: () => void;
}

let threePromise: Promise<typeof import("three")> | null = null;
/** three.js is a separate lazy chunk: it is only fetched when this is first called. */
/** A failed load (for example a stale dev build) is forgotten so the next call tries again. */
const loadThree = () => (threePromise ??= import("three").catch((e) => { threePromise = null; throw e; }));

/**
 * Full-screen transparent canvas used only while the chat opens or closes.
 * It owns no React state: the animation hook drives it through the imperative handle, so a 1-second transition
 * costs no React renders.
 */
export const PaperTransition = forwardRef<PaperHandle>(function PaperTransition(_props, ref) {
  const hostRef = useRef<HTMLDivElement>(null);
  const live = useRef<{
    canvas: HTMLCanvasElement;
    renderer: THREE.WebGLRenderer;
    scene: THREE.Scene;
    camera: THREE.OrthographicCamera;
    geometry: THREE.PlaneGeometry;
    material: THREE.ShaderMaterial;
    texture: THREE.Texture;
    mesh: THREE.Mesh;
    raf: number;
    vw: number;
    vh: number;
    tilt: number;
    render: () => void;
  } | null>(null);

  const end = () => {
    const s = live.current;
    if (!s) return;
    cancelAnimationFrame(s.raf);
    s.geometry.dispose();
    s.material.dispose();
    s.texture.dispose();
    s.renderer.dispose();
    s.renderer.forceContextLoss();
    s.canvas.remove();
    live.current = null;
  };

  useImperativeHandle(ref, () => ({
    preload: () => void loadThree().catch(() => undefined),

    async prepare({ rect, snapshot, crumple }) {
      end();
      const T = await loadThree();
      const host = hostRef.current;
      if (!host) return;

      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const dpr = Math.min(2, window.devicePixelRatio || 1);

      // a fresh canvas per transition: a canvas whose WebGL context was lost cannot be reused
      const canvas = document.createElement("canvas");
      canvas.setAttribute("aria-hidden", "true");
      Object.assign(canvas.style, { position: "fixed", inset: "0", width: "100vw", height: "100vh", pointerEvents: "none", opacity: "0" });
      host.appendChild(canvas);

      const renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true });
      renderer.setPixelRatio(dpr);
      renderer.setSize(vw, vh, false);
      renderer.setClearColor(0x000000, 0);

      const camera = new T.OrthographicCamera(-vw / 2, vw / 2, vh / 2, -vh / 2, 0.1, 2000);
      camera.position.z = 500;
      const scene = new T.Scene();

      const texture = await new Promise<THREE.Texture>((resolve, reject) => {
        const img = new Image();
        img.onload = () => {
          const t = new T.Texture(img);
          t.minFilter = T.LinearFilter;
          t.generateMipmaps = false;
          t.needsUpdate = true;
          resolve(t);
        };
        img.onerror = reject;
        img.src = snapshot;
      });

      const surface = getComputedStyle(document.documentElement).getPropertyValue("--surface").trim() || "#ffffff";
      const geometry = new T.PlaneGeometry(rect.width, rect.height, 48, 48);
      const material = new T.ShaderMaterial({
        uniforms: {
          uMap: { value: texture },
          uCrumple: { value: crumple },
          uTime: { value: 0 },
          uFade: { value: 0 },
          uSurface: { value: new T.Color(surface) },
        },
        vertexShader,
        fragmentShader,
        transparent: true,
        side: T.DoubleSide,
      });
      const mesh = new T.Mesh(geometry, material);
      mesh.position.set(rect.left + rect.width / 2 - vw / 2, -(rect.top + rect.height / 2 - vh / 2), 0);
      scene.add(mesh);

      const state = {
        canvas,
        renderer,
        scene,
        camera,
        geometry,
        material,
        texture,
        mesh,
        raf: 0,
        vw,
        vh,
        tilt: Math.random() > 0.5 ? 1 : -1,
        render: () => {},
      };
      state.render = () => {
        material.uniforms.uTime!.value = performance.now() / 1000;
        // tumble a little while crumpled so the ball feels thrown, never while flat (pixel-perfect swap)
        mesh.rotation.z = state.tilt * 0.21 * (material.uniforms.uCrumple!.value as number);
        renderer.render(scene, camera);
      };
      live.current = state;

      // One invisible render now: this uploads the texture and compiles the shaders ahead of time.
      state.render();
    },

    show() {
      const s = live.current;
      if (!s) return;
      s.canvas.style.opacity = "1";
      cancelAnimationFrame(s.raf);
      const loop = () => {
        s.render();
        s.raf = requestAnimationFrame(loop);
      };
      loop();
    },
    isPrepared: () => live.current !== null,

    setCrumple: (v) => {
      const s = live.current;
      if (s) s.material.uniforms.uCrumple!.value = v;
    },
    setFade: (v) => {
      const s = live.current;
      if (s) s.material.uniforms.uFade!.value = v;
    },
    setSquash: (sx, sy) => {
      const s = live.current;
      if (s) s.mesh.scale.set(sx, sy, 1);
    },
    moveTo: (x, y, scale) => {
      const s = live.current;
      if (!s) return;
      s.mesh.position.set(x - s.vw / 2, -(y - s.vh / 2), 0);
      s.mesh.scale.set(scale, scale, 1);
    },
    setOpacity: (v) => {
      const s = live.current;
      if (s) s.canvas.style.opacity = String(v);
    },
    end,
  }));

  return <div ref={hostRef} className="pointer-events-none fixed inset-0 z-[90]" aria-hidden="true" />;
});
