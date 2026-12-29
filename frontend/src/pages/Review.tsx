import { useEffect, useRef, useState } from "react";
import { api, offBeat, offPitch, post, type Line, type Piece, type Report, type Target } from "../api";
import PitchChart from "../components/PitchChart";

const signed = (v: number, d: number) => (v > 0 ? "+" : "") + v.toFixed(d);

export default function Review({ target }: { target: Target | null }) {
  const [pieces, setPieces] = useState<Piece[]>([]);
  const [pid, setPid] = useState(target?.piece_id ?? "");
  const [range, setRange] = useState(target ? `${target.line_from}-${target.line_to}` : "all");
  const [words, setWords] = useState<string[]>([]);
  const [recording, setRecording] = useState(false);
  const [clip, setClip] = useState<{ blob: Blob; url: string } | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const scored = target?.scored ?? true;
  const lineNos = pieces.find((p) => p.piece_id === pid)?.line_nos;
  const [from, to] = range === "all" ? [null, null] : range.split("-").map(Number);

  useEffect(() => {
    api<Piece[]>("/pieces").then((p) => { setPieces(p); setPid((v) => v || p[0]?.piece_id || ""); }).catch((e) => setError(e.message));
    return () => { if (recorder.current?.state === "recording") recorder.current.stop(); };
  }, []);
  useEffect(() => {
    const nos = lineNos?.filter((n) => from === null || (n >= from && n <= to!)) ?? [];
    Promise.all(nos.map((n) => api<Line>(`/pieces/${pid}/lines/${n}`)))
      .then((ls) => setWords(ls.map((l) => l.chars.map((c) => c.text).join(" ")))).catch((e) => setError(e.message));
  }, [pid, range, lineNos]);

  function keep(blob: Blob) {
    setClip((old) => { if (old) URL.revokeObjectURL(old.url); return { blob, url: URL.createObjectURL(blob) }; });
    setReport(null); setError(""); setStatus("");
  }
  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
      return setError("现在的打开方式不能录音（需要 HTTPS）。可以改用“上传音频”。");
    try { // 关掉降噪和自动增益，它们会扭曲唱腔
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
      const chunks: Blob[] = [];
      const r = new MediaRecorder(stream);
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = () => { stream.getTracks().forEach((t) => t.stop()); setRecording(false); keep(new Blob(chunks, { type: r.mimeType })); };
      r.start(); recorder.current = r; setRecording(true);
    } catch { setError("没拿到麦克风权限。请在浏览器设置里允许后再试。"); }
  }
  async function submit() {
    setBusy(true); setStatus("正在评测，请稍等…"); setError("");
    try {
      const form = new FormData();
      form.append("file", clip!.blob, "take");
      const { audio_id } = await api<{ audio_id: string }>("/recordings", { method: "POST", body: form });
      setReport(await post<Report>("/coach", { audio_id, piece_id: pid, line_from: from, line_to: to }));
    } catch (e) { setError((e as Error).message); }
    setBusy(false); setStatus("");
  }
  async function wipe() {
    if (!confirm("删除服务器上你的全部录音和练习记录？删除后不能恢复。")) return;
    try { await api("/my-data", { method: "DELETE" }); setClip(null); setReport(null); setStatus("已删除全部录音和记录。"); }
    catch (e) { setError((e as Error).message); }
  }

  return (
    <section>
      {target && <p>当前练习：{target.label}</p>}
      <div className="row">
        <select value={pid} aria-label="选段" onChange={(e) => { setPid(e.target.value); setRange("all"); }}>
          {pieces.map((p) => <option key={p.piece_id} value={p.piece_id}>{p.title}</option>)}
        </select>
        <select value={range} aria-label="范围" onChange={(e) => setRange(e.target.value)}>
          <option value="all">整段</option>
          {lineNos?.map((n) => <option key={n} value={`${n}-${n}`}>第 {n} 句</option>)}
          {from !== to && <option value={range}>第 {from}–{to} 句</option>}
        </select>
      </div>
      {words.map((w, i) => <p className="lyric" key={i}>{w}</p>)}
      {!scored && <p className="hint">念白练习：按节拍念出来，录完回听，不打分。录音只留在手机上。</p>}
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => (recording ? recorder.current?.stop() : start())}>{recording ? "停止录音" : "开始录音"}</button>
        <label className="file">上传音频<input type="file" accept="audio/*" onChange={(e) => e.target.files?.[0] && keep(e.target.files[0])} /></label>
      </div>
      {clip && <audio controls src={clip.url} />}
      {clip && scored && <button className="primary" disabled={busy || recording} onClick={submit}>评测这段录音</button>}
      {status && <p className="hint">{status}</p>}
      {error && <p className="bad">{error}</p>}
      {report && <>
        <div className="scores">
          <p><b>{report.result.pitch_score}</b>音准分</p>
          <p><b>{report.result.rhythm_score}</b>节奏分</p>
        </div>
        <p className="pre">{report.advice}</p>
        {report.mode === "offline" && <small>离线建议（固定话术）</small>}
        <PitchChart {...report.result} />
        <table>
          <thead><tr><th>字</th><th>音高（音分）</th><th>起音（拍）</th></tr></thead>
          <tbody>{report.result.chars.map((c, i) => (
            <tr key={i}>
              <td>{c.text}</td>
              <td className={offPitch(c) ? "bad" : ""}>{c.missing ? "未检出" : signed(c.cents!, 0)}</td>
              <td className={offBeat(c) ? "bad" : ""}>{c.missing ? "" : signed(c.beats!, 2)}</td>
            </tr>
          ))}</tbody>
        </table>
        <small>正数表示偏高或拖后，负数表示偏低或抢前；红字超出阈值。</small>
      </>}
      <div><button className="link" onClick={wipe}>删除我的全部录音和记录</button></div>
    </section>
  );
}
