"use client";

import { useEffect, useImperativeHandle, useRef, forwardRef } from "react";
import createGlobe from "cobe";

export interface GlobeRegion {
  zone: string;
  lat: number;
  lng: number;
  mean: number;
}

export interface GlobeHandle {
  focus: (zone: string) => void;
}

// Marker size and colour come from each grid's measured mean carbon intensity.
function colorFor(mean: number, max: number): [number, number, number] {
  const t = Math.min(1, mean / max);
  return [0.2 + 0.8 * t, 0.9 - 0.6 * t, 0.4 - 0.2 * t];
}

// phi that centres a longitude (calibrated against cobe's renderer).
const phiFor = (lng: number): number => -(lng * Math.PI) / 180 - 1.222;

const Globe = forwardRef<GlobeHandle, { regions: GlobeRegion[] }>(function Globe(
  { regions },
  handle,
) {
  const ref = useRef<HTMLCanvasElement>(null);
  const state = useRef({ phi: 0, theta: 0.6, targetPhi: null as number | null, drag: false });

  useImperativeHandle(handle, () => ({
    focus(zone: string) {
      const r = regions.find((x) => x.zone === zone);
      if (r) state.current.targetPhi = phiFor(r.lng);
    },
  }));

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const s = state.current;
    const max = Math.max(...regions.map((r) => r.mean), 1);
    const gb = regions.find((r) => r.zone === "GB");
    const loc = (r: GlobeRegion): [number, number] => [r.lat, r.lng];
    s.phi = phiFor(5);
    const size = canvas.offsetWidth;
    const globe = createGlobe(canvas, {
      width: size * 2,
      height: size * 2,
      devicePixelRatio: 1,
      phi: s.phi,
      theta: s.theta,
      dark: 1,
      diffuse: 1.2,
      mapSamples: 16000,
      mapBrightness: 5,
      baseColor: [0.15, 0.2, 0.25],
      markerColor: [0.3, 0.9, 0.5],
      glowColor: [0.1, 0.3, 0.25],
      markers: regions.map((r) => ({
        location: loc(r),
        size: 0.04 + 0.05 * (r.mean / max),
        color: colorFor(r.mean, max),
      })),
      arcs: gb
        ? regions
            .filter((r) => r.zone !== "GB")
            .map((r) => ({
              from: loc(gb),
              to: loc(r),
              color: [0.3, 0.9, 0.5] as [number, number, number],
            }))
        : [],
    });

    let lastX = 0;
    let lastY = 0;
    const down = (e: PointerEvent) => {
      s.drag = true;
      s.targetPhi = null;
      lastX = e.clientX;
      lastY = e.clientY;
      canvas.setPointerCapture(e.pointerId);
      canvas.style.cursor = "grabbing";
    };
    const move = (e: PointerEvent) => {
      if (!s.drag) return;
      s.phi += (e.clientX - lastX) / 150;
      s.theta = Math.max(-0.6, Math.min(0.9, s.theta + (e.clientY - lastY) / 300));
      lastX = e.clientX;
      lastY = e.clientY;
    };
    const up = () => {
      s.drag = false;
      canvas.style.cursor = "grab";
    };
    canvas.addEventListener("pointerdown", down);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", up);

    let raf = 0;
    const tick = () => {
      if (!s.drag) {
        if (s.targetPhi !== null) {
          const d = Math.atan2(Math.sin(s.targetPhi - s.phi), Math.cos(s.targetPhi - s.phi));
          s.phi += d * 0.08;
          if (Math.abs(d) < 0.002) s.targetPhi = null;
        } else {
          s.phi += 0.002; // idle auto-rotate
        }
      }
      globe.update({ phi: s.phi, theta: s.theta });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", up);
      canvas.removeEventListener("pointercancel", up);
      globe.destroy();
    };
  }, [regions]);

  return (
    <canvas
      ref={ref}
      style={{ width: "100%", aspectRatio: "1 / 1", maxWidth: 520, cursor: "grab", touchAction: "none" }}
    />
  );
});

export default Globe;
