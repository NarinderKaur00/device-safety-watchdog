import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Loader2 } from "lucide-react";
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Scatter, ComposedChart, CartesianGrid,
} from "recharts";
import api from "../api.js";

const statusColor = { Rising: "#e5484d", Stable: "#f5a623", Falling: "#30a46c" };

export default function EarlyWarning() {
  const [devices, setDevices] = useState([]);
  const [sel, setSel] = useState("");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/devices").then((r) => { setDevices(r.data); if (r.data[0]) setSel(r.data[0].device_id); });
  }, []);

  async function run() {
    const device = devices.find((d) => d.device_id === sel);
    if (!device) return;
    setBusy(true); setData(null);
    try {
      const res = await api.post("/early-warning", device);
      setData(res.data);
    } finally {
      setBusy(false);
    }
  }

  const chart = data
    ? data.months.map((m, i) => ({
        month: m, count: data.counts[i],
        anomaly: data.anomaly_months.includes(m) ? data.counts[i] : null,
      }))
    : [];

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">🔮 Early Warning (ML)</h1>
      <p className="mb-5 text-slate-500">Predicts rising danger from FDA injury-report trends (scikit-learn).</p>

      <div className="flex gap-3">
        <select value={sel} onChange={(e) => setSel(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-brand">
          {devices.map((d) => <option key={d.device_id} value={d.device_id}>{d.device_name} — {d.manufacturer}</option>)}
        </select>
        <button onClick={run} disabled={busy}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand to-indigo-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />} Analyze trend
        </button>
      </div>

      {data && (
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
          <div className="mt-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              ["Trend", data.status, statusColor[data.status] || "#64748b"],
              ["Early-warning score", `${data.early_warning_score}/100`, "#2563eb"],
              ["Total reports", data.total_reports.toLocaleString(), "#64748b"],
              ["Recent change", `${data.recent_change_pct > 0 ? "+" : ""}${data.recent_change_pct}%`, "#64748b"],
            ].map(([l, v, c]) => (
              <div key={l} className="rounded-2xl border border-slate-200 bg-white p-4">
                <div className="text-sm text-slate-500">{l}</div>
                <div className="mt-1 text-2xl font-bold" style={{ color: c }}>{v}</div>
              </div>
            ))}
          </div>

          <div className="mt-5 rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="mb-3 font-semibold text-slate-700">Adverse-event reports over time</h2>
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" />
                  <XAxis dataKey="month" tick={{ fontSize: 10 }} interval={Math.ceil(chart.length / 12)} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="count" stroke="#2563eb" dot={false} strokeWidth={2} />
                  <Scatter dataKey="anomaly" fill="#e5484d" />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <p className="text-xs text-slate-400">Red dots = ML-detected anomaly months (isolation forest).</p>
          </div>
        </motion.div>
      )}
    </div>
  );
}
