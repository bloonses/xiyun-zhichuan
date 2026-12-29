import { useEffect, useState } from "react";
import { api, type Target } from "../api";

type Exercise = { piece_id: string; focus: string[]; steps: { level: string; line_from: number; line_to: number; scored: boolean }[] };

export default function Practice({ onGo }: { onGo: (t: Target) => void }) {
  const [ex, setEx] = useState<Exercise | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Exercise>("/exercises").then(setEx).catch((e) => setError(e.message)); }, []);
  if (!ex) return <p className={error ? "bad" : "hint"}>{error || "正在出题…"}</p>;
  return (
    <section>
      <p>{ex.focus.length ? `这几个字还要练：${ex.focus.join("、")}` : "暂无薄弱字，从第一句开始。"}</p>
      <ol className="steps">
        {ex.steps.map((s) => (
          <li key={s.level}>
            <b>{s.level}</b>
            <span>{s.line_from === s.line_to ? `第 ${s.line_from} 句` : `第 ${s.line_from}–${s.line_to} 句`}{!s.scored && "，只录音回听，不打分"}</span>
            <button onClick={() => onGo({ piece_id: ex.piece_id, line_from: s.line_from, line_to: s.line_to, scored: s.scored, label: s.level })}>去录音</button>
          </li>
        ))}
      </ol>
    </section>
  );
}
