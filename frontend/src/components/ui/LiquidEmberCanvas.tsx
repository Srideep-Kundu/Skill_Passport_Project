import { useEffect, useRef } from "react";

const PALETTE: readonly (readonly [number, readonly [number, number, number]])[] = [
  [0, [3, 73, 89]],
  [0.18, [3, 104, 115]],
  [0.34, [3, 73, 89]],
  [0.45, [45, 166, 154]],
  [0.55, [3, 104, 115]],
  [0.64, [17, 133, 133]],
  [0.77, [115, 217, 207]],
  [0.89, [45, 166, 154]],
  [1, [3, 104, 115]],
];
const SHADOW_COLOR: readonly [number, number, number] = [3, 73, 89];
const BLUSH_COLOR: readonly [number, number, number] = [115, 217, 207];
const ACCENT_COLOR: readonly [number, number, number] = [3, 104, 115];
const SATIN_MIX: readonly [number, number, number] = [216, 242, 237];

const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const smooth = (t: number) => t * t * (3 - 2 * t);
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

interface LiquidEmberCanvasProps {
  className?: string;
}

/**
 * Exact React port of the reference `createEmberField` animated liquid teal
 * silk wave shader used behind primary action buttons in the supplied HTML.
 */
export function LiquidEmberCanvas({ className = "" }: LiquidEmberCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = 160;
    const h = 42;
    canvas.width = w;
    canvas.height = h;
    const image = ctx.createImageData(w, h);
    const data = image.data;

    const grain = new Float32Array(w * h);
    for (let i = 0; i < grain.length; i++) {
      grain[i] = ((Math.sin(i * 12.9898 + 78.233) * 43758.5453) % 1) * 1.15;
    }

    const renderFrame = (ms: number) => {
      const previewSatin = document.documentElement.dataset.previewButton === "satin";
      const t = (ms / 1000) * 1.85;
      for (let y = 0; y < h; y++) {
        const v = y / (h - 1);
        for (let x = 0; x < w; x++) {
          const u = x / (w - 1);
          const wave =
            0.055 * Math.sin(t * 0.85 + v * 2.8 + u * 4.1) +
            0.045 * Math.sin(t + u * 5.8 - v * 3.9);
          const q = clamp(u + wave + (v - 0.5) * -0.13, 0, 1);

          let j = 0;
          while (j < PALETTE.length - 2 && q > PALETTE[j + 1][0]) j++;
          const a = PALETTE[j];
          const b = PALETTE[j + 1];
          const f = smooth(clamp((q - a[0]) / (b[0] - a[0]), 0, 1));

          const dark =
            Math.exp(-((u - 0.33 - 0.03 * Math.sin(t)) ** 2 / 0.022 + (v - 0.88) ** 2 / 0.7)) * 0.19;
          const blush =
            Math.exp(-((u - 0.77 - 0.055 * Math.sin(t * 0.75)) ** 2 / 0.014 + (v - 0.13) ** 2 / 0.28)) *
            0.17;
          const teal =
            Math.exp(-((u - 0.52 - 0.04 * Math.cos(t * 0.8)) ** 2 / 0.009 + (v - 0.12) ** 2 / 0.3)) * 0.2;

          const idx = (y * w + x) * 4;
          const g = grain[y * w + x];
          for (let k = 0; k < 3; k++) {
            let c = mix(a[1][k], b[1][k], f);
            c = mix(c, SHADOW_COLOR[k], dark);
            c = mix(c, BLUSH_COLOR[k], blush);
            c = mix(c, ACCENT_COLOR[k], teal);
            data[idx + k] = clamp((previewSatin ? mix(c, SATIN_MIX[k], 0.68) : c) + g, 0, 255);
          }
          data[idx + 3] = 255;
        }
      }
      ctx.putImageData(image, 0, 0);
    };

    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    renderFrame(1200);
    if (reducedMotion) return;

    let rafId = 0;
    let cancelled = false;
    const start = performance.now();

    const loop = (now: number) => {
      if (cancelled) return;
      if (!document.hidden) {
        renderFrame(now - start + 1200);
      }
      rafId = window.requestAnimationFrame(loop);
    };
    rafId = window.requestAnimationFrame(loop);

    return () => {
      cancelled = true;
      window.cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 h-full w-full rounded-[inherit] block ${className}`}
    />
  );
}
