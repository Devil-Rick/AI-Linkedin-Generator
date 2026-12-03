import { memo, useId } from "react";

const ink = name => `rgb(var(--color-${name}))`;
/** Original C1 constructions. No stock icons, raster assets or animation loops. */
export default memo(function GeometricIllustration({ kind }) {
  const id = `sculpture-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const fill = `url(#${id})`;
  const plate = (x, y, width, height) => <rect x={x} y={y} width={width} height={height} rx="5" fill={fill} stroke={ink("engraving")} />;
  let construction;
  switch (kind) {
    case "studio": construction = <><ellipse cx="90" cy="100" rx="58" ry="12" fill={ink("recess")} />{plate(47,33,83,66)}{plate(42,25,83,66)}{plate(37,17,83,66)}<path d="M51 33h42M51 41h53M51 49h36M51 62h24" /><path className="metal-highlight" d="M85 62h18m7-6v12" /><path d="M128 30v58l-8 9m-75 7h52" opacity=".4" /></>; break;
    case "brand-dna": construction = <><path d="M90 9 130 32v48l-40 23-40-23V32Z" fill={fill} /><path d="M90 22 119 39v34L90 90 61 73V39Z" /><path d="m90 34 19 11v22L90 78 71 67V45Z" className="metal-highlight" /><path d="M90 9v25m40-2-21 13m21 35-21-13M90 103V78M50 80l21-13M50 32l21 13" /></>; break;
    case "knowledge": construction = <><path d="M42 30h40l18 20h39M42 30v55h57m1-35v35" />{plate(25,18,34,27)}{plate(122,37,34,27)}{plate(82,75,34,27)}<path className="metal-highlight" d="M33 28h18m-18 6h11m99 13h17m-17 6h10M91 85h16m-16 6h10" /><circle cx="99" cy="50" r="5" fill={ink("specular")} /></>; break;
    case "planner": construction = <>{plate(40,26,95,72)}{plate(34,18,95,72)}<path d="M34 38h95M54 12v15m55-15v15" />{[0,1,2].flatMap(row => [0,1,2,3].map(column => <rect key={`${row}-${column}`} x={47+column*19} y={49+row*13} width="8" height="5" rx="1" fill={ink(row===1 && column===2 ? "specular" : "engraving")} stroke="none" />))}</>; break;
    case "library": construction = [0,1,2].map(n => <g key={n}><path d={`M40 ${64-n*20} 87 ${44-n*20} 138 ${64-n*20} 138 ${79-n*20} 87 ${100-n*20} 40 ${79-n*20}Z`} fill={fill} /><path d={`m40 ${64-n*20} 47 21 51-21m-51 21v15`} /></g>); break;
    case "analytics": construction = <><ellipse cx="89" cy="85" rx="54" ry="15" /><ellipse cx="89" cy="85" rx="37" ry="9" /><path d="M89 85V19m-17 61V39m34 41V30m-51 49V52m68 27V57" strokeWidth="5" /><path className="metal-highlight" d="M89 65V19m17 30V30m-34 9v15" /><circle cx="89" cy="15" r="3" fill={ink("specular")} /></>; break;
    case "settings": construction = <>{plate(42,15,91,83)}<path d="M63 31v51m24-51v51m24-51v51" /><g fill={fill}><rect x="55" y="43" width="16" height="12" rx="4" /><rect x="79" y="64" width="16" height="12" rx="4" /><rect x="103" y="32" width="16" height="12" rx="4" /></g><path className="metal-highlight" d="M59 47h8m16 21h8m16-32h8" /></>; break;
    default: return null;
  }
  return <svg className="geometric-illustration" viewBox="0 0 180 116" fill="none" stroke={ink("engraving")} strokeWidth="1" aria-hidden="true" focusable="false">
    <defs><linearGradient id={id} x2=".7" y2="1"><stop stopColor={ink("metal")} /><stop offset=".48" stopColor={ink("material-top")} /><stop offset="1" stopColor={ink("recess")} /></linearGradient></defs>
    {construction}
  </svg>;
});
