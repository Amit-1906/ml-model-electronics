import { useMemo, useState } from "react";
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, Tooltip, ReferenceLine } from "recharts";
import PageHeader from "../components/PageHeader";

function genSignal(type: string, n = 128) {
  const t = Array.from({ length: n }, (_, i) => i);
  const base = t.map((x) => 30 + 0.005 * (600 + 150 * Math.sin(x / 20)));
  let y: number[];
  switch (type) {
    case "noisy": y = base.map((v, i) => v + Math.sin(i / 3) * 1.2 + (Math.random() - 0.5) * 0.8); break;
    case "steps": y = base.map((v, i) => v - (i > 60 && i < 90 ? 6 : 0)); break;
    case "transient": y = base.map((v, i) => v + (i === 64 ? 15 : 0)); break;
    default: y = base;
  }
  return t.map((x, i) => ({ x, raw: +y[i].toFixed(3) }));
}

function movingAverage(y: number[], w = 5) {
  return y.map((_, i) => { const s = Math.max(0, i - w), e = i + 1; return +(y.slice(s, e).reduce((a, b) => a + b, 0) / (e - s)).toFixed(3); });
}

export default function SignalLab() {
  const [sig, setSig] = useState("noisy");
  const data = useMemo(() => genSignal(sig), [sig]);
  const filtered = useMemo(() => { const y = data.map((d) => d.raw); const f = movingAverage(y, 5); return data.map((d, i) => ({ ...d, filtered: f[i] })); }, [data]);
  const spectrum = useMemo(() => {
    const y = data.map((d) => d.raw - data.reduce((a, b) => a + b.raw, 0) / data.length);
    const n = y.length;
    const mags = Array.from({ length: n / 2 }, (_, k) => { let re = 0, im = 0; for (let t = 0; t < n; t++) { re += y[t] * Math.cos((2 * Math.PI * k * t) / n); im -= y[t] * Math.sin((2 * Math.PI * k * t) / n); } return { freq: k, mag: +Math.sqrt(re * re + im * im).toFixed(3) }; });
    return mags.slice(0, 32);
  }, [data]);

  return (
    <div>
      <PageHeader title="Signal Processing Laboratory" subtitle="Raw / filtered signals, frequency analysis, feature preview (demo signals)" />
      <div className="mb-4 flex gap-2">{["noisy", "steps", "transient"].map((s) => (
        <button key={s} onClick={() => setSig(s)} className={`btn-ghost !py-1.5 ${sig === s ? "!border-electric !text-electric" : ""}`}>{s}</button>
      ))}</div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">Raw vs. Filtered</h3>
          <ResponsiveContainer width="100%" height={220}><LineChart data={filtered}><XAxis dataKey="x" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} /><Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} /><Line dataKey="raw" stroke="#64748b" strokeWidth={1} dot={false} /><Line dataKey="filtered" stroke="#3b82f6" strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer>
        </div>
        <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">Frequency Spectrum (|FFT|)</h3>
          <ResponsiveContainer width="100%" height={220}><LineChart data={spectrum}><XAxis dataKey="freq" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} /><ReferenceLine y={0} stroke="#1e3a5f" /><Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} /><Line dataKey="mag" stroke="#14b8a6" strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer>
        </div>
      </div>
      <div className="card-pad mt-4"><h3 className="mb-3 text-sm font-semibold">Extracted Feature Preview (window)</h3>
        <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
          <Feat name="mean" v={(data.reduce((a, b) => a + b.raw, 0) / data.length).toFixed(3)} />
          <Feat name="rms" v={Math.sqrt(data.reduce((a, b) => a + b.raw ** 2, 0) / data.length).toFixed(3)} />
          <Feat name="std" v={Math.sqrt(data.reduce((a, b) => a + (b.raw - data.reduce((x, y) => x + y.raw, 0) / data.length) ** 2, 0) / data.length).toFixed(3)} />
          <Feat name="p2p" v={(Math.max(...data.map((d) => d.raw)) - Math.min(...data.map((d) => d.raw))).toFixed(3)} />
        </div>
        <p className="mt-3 text-xs text-slate-400">The backend ML pipeline computes 123 features per window: statistical (11×5), frequency (7×5), wavelet energy (4×5), and electrical (13). See /ml/signal_processing.</p>
      </div>
    </div>
  );
}

function Feat({ name, v }: { name: string; v: string }) {
  return (<div className="rounded-lg bg-slate-100 p-3 dark:bg-navy-800"><div className="text-xs text-slate-400">{name}</div><div className="font-mono text-sm font-semibold">{v}</div></div>);
}
