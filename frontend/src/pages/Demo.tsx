import { useEffect, useRef, useState } from "react";
import { api, type Line, type Piece } from "../api";

export default function Demo() {
  const [pieces, setPieces] = useState<Piece[]>([]);
  const [pid, setPid] = useState("");
  const [lines, setLines] = useState<Line[]>([]);
  const [now, setNow] = useState([-1, 0]); // [句号, 播放秒数]
  const [error, setError] = useState("");
  const [audio] = useState(() => ({ current: new Audio() }));
  const frame = useRef(0);
  const piece = pieces.find((p) => p.piece_id === pid);

  useEffect(() => {
    api<Piece[]>("/pieces").then((p) => { setPieces(p); setPid(p[0]?.piece_id ?? ""); }).catch((e) => setError(e.message));
    return () => { audio.current.pause(); cancelAnimationFrame(frame.current); };
  }, []);
  useEffect(() => {
    if (!piece) return;
    audio.current.pause(); setLines([]);
    Promise.all(piece.line_nos.map((n) => api<Line>(`/pieces/${piece.piece_id}/lines/${n}`))).then(setLines).catch((e) => setError(e.message));
  }, [piece]);

  function play(line: Line) {
    const a = audio.current;
    cancelAnimationFrame(frame.current);
    a.src = line.audio_url;
    a.play().then(function tick() {
      setNow([line.line_no, a.currentTime]);
      if (!a.paused && !a.ended) frame.current = requestAnimationFrame(() => tick());
      else setNow([-1, 0]);
    }).catch((e) => e.name !== "AbortError" && setError("范唱播放失败，请再点一次。"));
  }

  return (
    <section>
      <select value={pid} aria-label="选段" onChange={(e) => setPid(e.target.value)}>
        {pieces.map((p) => <option key={p.piece_id} value={p.piece_id}>{p.title}</option>)}
      </select>
      {piece && <p className="hint">板式：{piece.banshi}，每分钟 {piece.bpm} 拍</p>}
      {lines.map((l) => (
        <article key={l.line_no}>
          <div className="meta"><span>第 {l.line_no} 句（{l.part}）</span><button onClick={() => play(l)}>播放范唱</button></div>
          <p className="lyric">{l.chars.map((c, i) => (
            <span key={i} className={now[0] === l.line_no && now[1] >= c.start && now[1] < c.end ? "on" : ""}>{c.text}</span>
          ))}</p>
        </article>
      ))}
      {error && <p className="bad">{error}</p>}
    </section>
  );
}
