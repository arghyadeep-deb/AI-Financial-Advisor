import { useLayoutEffect, useRef, useState } from "react";

/** Measures a container's width so an SVG can be drawn at 1:1 scale (text stays 12px+ at phone width). */
export function useWidth(initial = 560) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(initial);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const set = () => { const n = Math.floor(el.getBoundingClientRect().width); if (n > 0) setW(Math.max(240, n)); };
    set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}
