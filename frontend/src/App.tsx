import { useState } from "react";
import type { Target } from "./api";
import Explain from "./pages/Explain";
import Demo from "./pages/Demo";
import Practice from "./pages/Practice";
import Review from "./pages/Review";

const TABS = ["讲", "示", "练", "评"];

export default function App() {
  const [tab, setTab] = useState("讲");
  const [target, setTarget] = useState<Target | null>(null);
  return (
    <>
      <header><h1>戏韵智传</h1><p>保定老调学唱陪练。AI 只做练习辅助，不替代传承人教学。</p></header>
      <main>
        <div hidden={tab !== "讲"}><Explain /></div>
        {tab === "示" && <Demo />}
        {tab === "练" && <Practice onGo={(t) => { setTarget(t); setTab("评"); }} />}
        {tab === "评" && <Review target={target} />}
      </main>
      <nav>{TABS.map((t) => <button key={t} aria-current={t === tab} onClick={() => { if (target && !target.scored) setTarget(null); setTab(t); }}>{t}</button>)}</nav>
    </>
  );
}
