import { useEffect, useRef } from "react";

// faint to strong: lilac, rose, peach, deep rose, plum
const STOPS = [[227, 214, 243], [251, 213, 222], [255, 205, 182], [217, 138, 165], [123, 45, 91]];
const GAP = 22;
const REACH = 130;
const smooth = (a, b, v) => {
  const t = Math.min(1, Math.max(0, (v - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
const colour = (v) => {
  const at = Math.min(0.999, Math.max(0, v)) * (STOPS.length - 1);
  const i = Math.floor(at);
  return `rgb(${STOPS[i].map((c, k) => Math.round(c + (STOPS[i + 1][k] - c) * (at - i))).join()})`;
};

/** A field of marks that rises and fades in waves. Marks near the pointer fade away, then come back. */
export default function Dots() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const hero = canvas.parentElement;
    const ctx = canvas.getContext("2d");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let dots = [], w, h, frame, pointer = null, grown = still ? 1 : 0;

    const layout = () => {
      const ratio = Math.min(2, window.devicePixelRatio || 1);
      w = hero.clientWidth;
      h = hero.clientHeight;
      canvas.width = w * ratio;
      canvas.height = h * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      dots = [];
      const narrow = w <= 860;
      for (let row = 0, y = GAP / 2; y < h + GAP; y += GAP * 0.87, row++)
        for (let x = row % 2 ? GAP : GAP / 2; x < w + GAP; x += GAP) {
          const u = x / w, v = y / h;
          // keep clear of the words: they sit on the left, or at the top on a phone
          let edge = narrow ? smooth(0.7, 0.86, v + 0.05 * Math.sin(u * 6)) : smooth(0.46, 0.8, u + 0.07 * Math.sin(v * 5 + 0.6));
          edge *= 1 - smooth(narrow ? 0.88 : 0.74, 1, v); // melt into the section below
          if (edge < 0.02) continue;
          const a = x / 150, b = y / 150;
          const wave = 0.5 + 0.5 * Math.sin(a * 1.25 + b * 1.5 + 1.1 * Math.sin(b * 1.1 - a * 0.5));
          dots.push({ x, y, r: GAP * 0.47 * edge * (0.2 + 0.8 * wave), fill: colour(wave * (0.35 + 0.65 * edge)), fade: 0, delay: narrow ? 1 - v : 1 - u });
        }
    };
    const draw = () => {
      frame = 0;
      ctx.clearRect(0, 0, w, h);
      let moving = grown < 1;
      grown = Math.min(1, grown + 0.02);
      for (const d of dots) {
        const near = pointer ? 1 - smooth(REACH * 0.25, REACH, Math.hypot(d.x - pointer.x, d.y - pointer.y)) : 0;
        d.fade += (near - d.fade) * (near > d.fade ? 0.2 : 0.04);
        if (Math.abs(near - d.fade) > 0.01) moving = true;
        const r = d.r * smooth(d.delay * 0.6, d.delay * 0.6 + 0.4, grown) * (1 - 0.85 * d.fade);
        if (r < 0.3) continue;
        ctx.fillStyle = d.fill;
        ctx.beginPath();
        ctx.arc(d.x, d.y, r, 0, 7);
        ctx.fill();
      }
      if (moving) wake(); // stops by itself once everything has settled
    };
    const wake = () => (frame ||= requestAnimationFrame(draw));
    const move = (e) => {
      const box = canvas.getBoundingClientRect();
      pointer = { x: e.clientX - box.left, y: e.clientY - box.top };
      wake();
    };
    const leave = () => {
      pointer = null;
      wake();
    };
    const size = new ResizeObserver(() => {
      layout();
      wake();
    });
    size.observe(hero);
    if (!still) {
      hero.addEventListener("pointermove", move);
      hero.addEventListener("pointerleave", leave);
    }
    return () => {
      size.disconnect();
      cancelAnimationFrame(frame);
      hero.removeEventListener("pointermove", move);
      hero.removeEventListener("pointerleave", leave);
    };
  }, []);
  return <canvas ref={ref} className="dots" aria-hidden="true" />;
}
