import { useCallback, useLayoutEffect, useRef } from "react";

/**
 * Exact React port of the reference `slideNav()` and `sliderPosition()`
 * indicator animation. Keeps a single `.nav-slider` element alive and glides
 * it smoothly from its previous measured geometry to the active button's
 * geometry using `420ms cubic-bezier(.22,.85,.25,1)`.
 */
export function useSlidingNav(activeId: string | null, enabled: boolean, itemsKey: string) {
  const navRef = useRef<HTMLElement | null>(null);
  const sliderRef = useRef<HTMLSpanElement | null>(null);
  const hasMeasuredRef = useRef(false);
  const prevGroupRef = useRef<string | null>(null);

  const measureAndApply = useCallback((immediate: boolean) => {
    const nav = navRef.current;
    const slider = sliderRef.current;
    if (!nav || !slider) return;

    const active = nav.querySelector<HTMLElement>('[aria-current="page"]');
    if (!active) {
      slider.style.opacity = "0";
      return;
    }

    const target = {
      x: active.offsetLeft,
      y: active.offsetTop,
      w: active.offsetWidth,
      h: active.offsetHeight,
    };

    const apply = (r: { x: number; y: number; w: number; h: number }) => {
      slider.style.transform = `translate(${r.x}px, ${r.y}px)`;
      slider.style.width = `${r.w}px`;
      slider.style.height = `${r.h}px`;
    };

    if (immediate) {
      slider.style.transition = "none";
      apply(target);
      slider.style.opacity = "1";
      // Force synchronous reflow so the next transition starts cleanly
      void slider.offsetWidth;
      slider.style.transition = "";
    } else {
      slider.style.opacity = "1";
      apply(target);
    }
  }, []);

  useLayoutEffect(() => {
    if (!enabled) {
      hasMeasuredRef.current = false;
      return;
    }

    const groupChanged = prevGroupRef.current !== null && prevGroupRef.current !== itemsKey;
    prevGroupRef.current = itemsKey;

    const immediate = !hasMeasuredRef.current || groupChanged;
    measureAndApply(immediate);
    hasMeasuredRef.current = true;
  }, [activeId, enabled, itemsKey, measureAndApply]);

  useLayoutEffect(() => {
    if (!enabled) return;

    const handleResize = () => measureAndApply(true);
    window.addEventListener("resize", handleResize);

    const nav = navRef.current;
    const observer =
      typeof ResizeObserver !== "undefined" && nav
        ? new ResizeObserver(() => measureAndApply(true))
        : null;
    if (observer && nav) observer.observe(nav);

    let active = true;
    document.fonts?.ready?.then(() => {
      if (active) measureAndApply(true);
    });

    return () => {
      active = false;
      window.removeEventListener("resize", handleResize);
      observer?.disconnect();
    };
  }, [enabled, measureAndApply]);

  return { navRef, sliderRef };
}
