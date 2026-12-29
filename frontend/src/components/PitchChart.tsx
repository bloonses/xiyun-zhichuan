import { offBeat, offPitch, type Result } from "../api";

export default function PitchChart({ curve, chars }: Result) {
  if (curve.length < 2) return null;
  const W = 340, H = 160, t0 = curve[0][0], t1 = curve[curve.length - 1][0];
  const all = curve.flatMap((p) => [p[1], p[2]]);
  const lo = Math.min(...all) - 1, hi = Math.max(...all) + 1;
  const x = (t: number) => ((t - t0) / (t1 - t0)) * W;
  const y = (m: number) => H - ((m - lo) / (hi - lo)) * H;
  const path = (k: 1 | 2) => curve.map((p, i) => `${i && p[0] - curve[i - 1][0] < 0.08 ? "L" : "M"}${x(p[0])},${y(p[k])}`).join("");
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H + 20}`} role="img" aria-label="音高曲线对比">
        {chars.map((c, i) => (
          <g key={i}>
            {(offPitch(c) || offBeat(c)) && <rect className="flag" x={x(c.start)} width={x(c.end) - x(c.start)} height={H} />}
            <text x={x((c.start + c.end) / 2)} y={H + 14}>{c.text}</text>
          </g>
        ))}
        <path className="ref" d={path(1)} /><path className="usr" d={path(2)} />
      </svg>
      <figcaption><span className="ref">蓝线：范唱</span><span className="usr">红线：你的演唱（已对齐调高和时间）</span></figcaption>
    </figure>
  );
}
