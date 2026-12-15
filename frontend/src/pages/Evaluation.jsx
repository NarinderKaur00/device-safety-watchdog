import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import api from "../api.js";

function Metric({ label, value, delay }) {
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}
      className="rounded-2xl border border-slate-200 bg-white p-5 text-center">
      <div className="text-3xl font-bold text-brand">{value}</div>
      <div className="mt-1 text-sm text-slate-500">{label}</div>
    </motion.div>
  );
}

export default function Evaluation() {
  const [m, setM] = useState(null);
  useEffect(() => { api.get("/evaluation").then((r) => setM(r.data)); }, []);
  if (!m) return <div className="text-slate-400">Running benchmark…</div>;

  const c = m.confusion;
  const cells = [
    ["Caught (TP)", c.tp, "#30a46c"], ["Missed (FN)", c.fn, "#e5484d"],
    ["False alarm (FP)", c.fp, "#f5a623"], ["Correct clear (TN)", c.tn, "#30a46c"],
  ];
  const pct = (x) => `${Math.round(x * 100)}%`;

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">📊 Evaluation</h1>
      <p className="mb-5 text-slate-500">Tested on {m.n} labeled devices (recalled vs. clear).</p>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Metric label="Accuracy" value={pct(m.accuracy)} delay={0} />
        <Metric label="Precision" value={pct(m.precision)} delay={0.08} />
        <Metric label="Recall" value={pct(m.recall)} delay={0.16} />
        <Metric label="F1 score" value={pct(m.f1)} delay={0.24} />
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 font-semibold text-slate-700">Confusion matrix</h2>
          <div className="grid grid-cols-2 gap-3">
            {cells.map(([l, v, col]) => (
              <div key={l} className="rounded-xl p-4 text-center" style={{ background: `${col}15` }}>
                <div className="text-2xl font-bold" style={{ color: col }}>{v}</div>
                <div className="text-xs text-slate-500">{l}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 font-semibold text-slate-700">Per-device results</h2>
          <div className="max-h-72 overflow-y-auto text-sm">
            {m.rows.map((r, i) => (
              <div key={i} className="flex items-center justify-between border-b border-slate-100 py-1.5">
                <span className="text-slate-600">{r.device}</span>
                <span className={`text-xs font-medium ${r.outcome.includes("correct") ? "text-emerald-600" : r.outcome.includes("FALSE") ? "text-amber-600" : "text-rose-600"}`}>
                  {r.outcome}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
