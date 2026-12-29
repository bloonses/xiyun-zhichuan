import { useState } from "react";
import { post } from "../api";

type Answer = { answer: string; mode: string; citations: { id: string; title: string; text: string }[] };
type Msg = { q: string; a?: Answer; error?: string };
const SAMPLES = ["经典剧目有哪些？", "什么是板腔体？", "老调的行当有哪些？"];

export default function Explain() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  async function ask(q: string) {
    if (!q.trim() || busy) return;
    const i = msgs.length;
    const put = (m: Msg) => setMsgs((all) => [...all.slice(0, i), m]);
    setBusy(true); setText(""); put({ q });
    try { put({ q, a: await post<Answer>("/chat", { question: q }) }); }
    catch (e) { put({ q, error: (e as Error).message }); }
    setBusy(false);
  }

  return (
    <section>
      {!msgs.length && <p className="hint">问剧目、唱腔、历史。资料里没有的，会直接告诉你没有。</p>}
      {msgs.map((m, i) => (
        <div key={i}>
          <p className="q">{m.q}</p>
          <div className="a">
            {m.a ? <>
              <p className="pre">{m.a.answer}</p>
              {m.a.citations.map((c) => <details key={c.id}><summary>引用 [{c.id}] {c.title}</summary>{c.text}</details>)}
              {m.a.mode === "offline" && <small>离线模式，直接展示资料原文</small>}
            </> : <p className={m.error ? "bad" : "hint"}>{m.error ?? "正在查资料…"}</p>}
          </div>
        </div>
      ))}
      <div className="chips">{SAMPLES.map((q) => <button key={q} disabled={busy} onClick={() => ask(q)}>{q}</button>)}</div>
      <div className="ask">
        <input value={text} maxLength={500} placeholder="输入问题" aria-label="输入问题"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.nativeEvent.isComposing && ask(text)} />
        <button className="primary" disabled={busy} onClick={() => ask(text)}>发送</button>
      </div>
    </section>
  );
}
