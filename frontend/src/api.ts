export type Piece = { piece_id: string; title: string; banshi: string; bpm: number; line_nos: number[] };
export type Line = { line_no: number; part: string; audio_url: string; chars: { text: string; start: number; end: number }[] };
export type Char = { text: string; cents: number | null; beats: number | null; missing: boolean; start: number; end: number };
export type Result = { pitch_score: number; rhythm_score: number; chars: Char[]; curve: [number, number, number][] };
export type Report = { result: Result; advice: string; mode: string };
export type Target = { piece_id: string; line_from: number; line_to: number; scored: boolean; label: string };
export const offPitch = (c: Char) => c.missing || Math.abs(c.cents!) > 30;
export const offBeat = (c: Char) => !c.missing && Math.abs(c.beats!) > 0.125;

function deviceId() {
  let id = localStorage.getItem("xiyun-device");
  if (!id) { // getRandomValues 在 HTTP 下也可用
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem("xiyun-device", id);
  }
  return id;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("X-Device-Id", deviceId());
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const res = await fetch("/api" + path, { ...init, headers }).catch(() => { throw new Error("连不上服务器，请检查网络后重试。"); });
  if (!res.ok) {
    const detail = await res.json().then((d) => d.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `请求失败（${res.status}），请重试。`);
  }
  return res.json();
}
export const post = <T>(path: string, body: unknown) => api<T>(path, { method: "POST", body: JSON.stringify(body) });
