import { useEffect } from "react";

const NS = "http://www.w3.org/2000/svg";
// only Chromium browsers can bend the page behind an element; others keep the frosted glass from the CSS
const canBend = () =>
  Boolean(navigator.userAgentData?.brands.some((b) => b.brand === "Chromium")) &&
  !window.matchMedia("(prefers-reduced-transparency: reduce)").matches;
let count = 0;

/** A picture of how far each pixel is pushed: nothing in the middle, strongly inward at the rounded edge. */
function bendMap(w, h, radius, rim) {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(w, h);
  const r = Math.min(radius, w / 2, h / 2);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const px = x + 0.5 - w / 2, py = y + 0.5 - h / 2;
      const qx = Math.abs(px) - (w / 2 - r), qy = Math.abs(py) - (h / 2 - r);
      const corner = Math.hypot(Math.max(qx, 0), Math.max(qy, 0));
      const inside = r - corner - Math.min(Math.max(qx, qy), 0); // distance from the edge
      const push = Math.max(0, 1 - inside / rim) ** 2;
      let nx = 0, ny = 0;
      if (qx > 0 && qy > 0) [nx, ny] = [(qx / corner) * Math.sign(px), (qy / corner) * Math.sign(py)];
      else if (qx > qy) nx = Math.sign(px);
      else ny = Math.sign(py);
      img.data.set([128 - nx * push * 127, 128 - ny * push * 127, 128, 255], (y * w + x) * 4);
    }
  ctx.putImageData(img, 0, 0);
  return canvas.toDataURL();
}

/** Makes an element bend what is behind it near its edges, like thick glass. */
export function useLiquid(ref, { rim = 22, strength = 46, blur = 3 } = {}) {
  useEffect(() => {
    const el = ref.current;
    if (!el || !canBend()) return;
    const id = `liquid-${++count}`;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("aria-hidden", "true");
    svg.style.cssText = "position:absolute;width:0;height:0";
    document.body.append(svg);
    const fit = () => {
      const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight);
      if (!w || !h) return;
      const map = bendMap(w, h, parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, rim);
      svg.innerHTML = `<filter id="${id}" x="0" y="0" width="${w}" height="${h}" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
        <feGaussianBlur in="SourceGraphic" stdDeviation="${blur}" result="soft"/>
        <feImage href="${map}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="map"/>
        <feDisplacementMap in="soft" in2="map" scale="${strength}" xChannelSelector="R" yChannelSelector="G"/></filter>`;
      el.style.backdropFilter = `url(#${id}) saturate(1.6)`;
    };
    const watch = new ResizeObserver(fit);
    watch.observe(el);
    return () => {
      watch.disconnect();
      svg.remove();
      el.style.backdropFilter = "";
    };
  }, [ref, rim, strength, blur]);
}
