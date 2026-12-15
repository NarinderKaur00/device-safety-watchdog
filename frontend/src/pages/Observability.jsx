import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import api from "../api.js";

export default function Observability() {
  const [metrics, setMetrics] = useState(null);
  useEffect(() => { api.get("/metrics").then((r) => setMetrics(r.data)); }, []);

  if (!metrics) return <div className="text-slate-400">Loading…</div>;
  if (metrics.length === 0)
    return (
      <div>
        <h1 className="text-2xl font-bold text-slate-800">📈 Observability</h1>
        <p className="mt-3 rounded-xl bg-slate-100 p-4 text-slate-500">
          No agent timings yet. Run an investigation and per-agent latency will appear here.
        </p>
      </div>
    );

  const sorted = [...metrics].sort((a, b) => b.avg_ms - a.avg_ms);

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">📈 Observability</h1>
      <p className="mb-5 text-slate-500">Per-agent latency, recorded on every run.</p>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 font-semibold text-slate-700">Average latency (ms)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sorted} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="agent" tick={{ fontSize: 12 }} width={90} />
                <Tooltip />
                <Bar dataKey="avg_ms" fill="#2563eb" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 font-semibold text-slate-700">Latency breakdown</h2>
          <table className="w-full text-left text-sm">
            <thead className="text-slate-500">
              <tr><th className="py-2">Agent</th><th>Calls</th><th>Avg</th><th>P50</th><th>P95</th></tr>
            </thead>
            <tbody>
              {metrics.map((m) => (
                <tr key={m.agent} className="border-t border-slate-100">
                  <td className="py-2 font-medium text-slate-700">{m.agent}</td>
                  <td className="text-slate-500">{m.calls}</td>
                  <td className="text-slate-500">{m.avg_ms}</td>
                  <td className="text-slate-500">{m.p50_ms}</td>
                  <td className="text-slate-500">{m.p95_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
