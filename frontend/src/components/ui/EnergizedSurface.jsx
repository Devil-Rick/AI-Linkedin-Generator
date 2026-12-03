import { useId } from "react";

const HEX = "M120 5 Q124 5 128 8 L226 64 Q232 68 232 75 L232 201 Q232 208 226 212 L128 268 Q120 273 112 268 L14 212 Q8 208 8 201 L8 75 Q8 68 14 64 L112 8 Q116 5 120 5 Z";
const RECT = "M18 5 H582 Q595 5 595 18 V312 Q595 325 582 325 H18 Q5 325 5 312 V18 Q5 5 18 5 Z";

function filament(hex) {
  const points = hex ? [[120,5],[232,70],[232,206],[120,271],[8,206],[8,70],[120,5]] : [[18,5],[582,5],[595,18],[595,312],[582,325],[18,325],[5,312],[5,18],[18,5]];
  let path = "";
  points.slice(0, -1).forEach(([x, y], i) => {
    const [endX, endY] = points[i + 1];
    const length = Math.hypot(endX - x, endY - y);
    for (let j = 0; j < 18; j++) {
      const t = j / 18;
      const jitter = Math.sin(j * 7.3 + i * 3.1) * Math.sin(j * 2.7) * .8;
      path += `${path ? "L" : "M"}${(x + (endX - x) * t - (endY - y) / length * jitter).toFixed(2)} ${(y + (endY - y) * t + (endX - x) / length * jitter).toFixed(2)} `;
    }
  });
  return path + "Z";
}
const FILAMENTS = { hexagon: filament(true), rectangle: filament(false) };
const ink = name => `rgb(var(--color-${name}))`;

/** Decorative layers only. Put this inside an .energized-surface semantic host.
 * Paths, dash patterns, filter widths and gradient stops match approved C1.
 * Content and click/focus semantics remain the responsibility of the host. */
export default function EnergizedSurface({ shape = "rectangle" }) {
  const id = `material-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const hex = shape === "hexagon";
  const path = hex ? HEX : RECT;
  const url = suffix => `url(#${id}-${suffix})`;
  return <svg className="energized-material" viewBox={hex ? "0 0 240 276" : "0 0 600 330"} preserveAspectRatio="none" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id={`${id}-base`} x2=".3" y2="1"><stop stopColor={ink("material-top")} /><stop offset=".6" stopColor={ink("surface")} /><stop offset="1" stopColor={ink("recess")} /></linearGradient>
      <linearGradient id={`${id}-edge`} x1="0" y1="0" x2="1" y2="1">
        <stop stopColor={ink("specular")} /><stop offset=".22" stopColor={ink("light")} /><stop offset=".43" stopColor={ink("secondary-light")} /><stop offset=".63" stopColor={ink("specular")} /><stop offset=".78" stopColor={ink("light")} /><stop offset="1" stopColor={ink("specular")} />
      </linearGradient>
      <filter id={`${id}-soft`} x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="6" /></filter>
      <filter id={`${id}-fine`} x="-15%" y="-15%" width="130%" height="130%"><feGaussianBlur stdDeviation="1.3" /></filter>
      <clipPath id={`${id}-clip`}><path d={path} /></clipPath>
    </defs>
    <path d={path} fill={url("base")} stroke={ink("border")} strokeWidth="1.2" />
    <g className="energized-light" fill="none" stroke={url("edge")} pathLength="100">
      <path d={path} pathLength="100" strokeWidth="5" strokeDasharray="9 5 3 8 12 3 5 7 4 6 11 5 7 2 9 4" filter={url("soft")} opacity=".42" />
      <g clipPath={url("clip")}><path d={path} pathLength="100" strokeWidth="14" strokeDasharray="7 9 12 7 5 6 13 5 4 8" strokeDashoffset="13" filter={url("soft")} opacity=".45" /></g>
      <path d={path} strokeWidth=".8" opacity=".55" />
      <path d={FILAMENTS[hex ? "hexagon" : "rectangle"]} stroke={ink("specular")} strokeWidth=".55" opacity=".7" />
      <path d={path} pathLength="100" strokeWidth="2.4" strokeDasharray="3 9 1 7 6 5 2 8 4 12 1 4 6 11 3 8" filter={url("fine")} opacity=".8" />
      <path d={path} pathLength="100" stroke={ink("specular")} strokeWidth=".8" strokeDasharray=".6 14 1.5 8 .3 11 2 17 .5 10 1 9" opacity=".95" />
    </g>
  </svg>;
}
