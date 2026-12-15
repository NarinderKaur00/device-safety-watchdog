import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Play, Loader2, FileSearch } from "lucide-react";
import api from "../api.js";

const AGENT_ICON = {
  Intake: "📝", Investigator: "🔍", Risk: "⚠️", Regulatory: "📋", Critic: "🧐", Finalize: "✅",
};

function statusColor(d) {
  if (!d) return "#64748b";
  if (d.alert) return "#e5484d";
  if (d.action === "Monitor") return "#f5a623";
  return "#30a46c";
}

export default function Investigate() {
  const [devices, setDevices] = useState([]);
  const [sel, setSel] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.get("/devices").then((r) => { setDevices(r.data); if (r.data[0]) setSel(r.data[0].device_id); });
  }, []);

  async function run() {
    const device = devices.find((d) => d.device_id === sel);
    if (!device) return;
    setBusy(true); setResult(null);
    try {
      const { data } = await api.post("/investigate", device);
      setResult(data);
    } catch {
      setResult({ error: "Investigation failed — is Ollama running?" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">Investigate</h1>
      <p className="mb-5 text-slate-500">A crew of AI agents examines a device and issues a cited verdict.</p>

      <div className="flex flex-wrap items-center gap-3">
        <select value={sel} onChange={(e) => setSel(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-brand">
          {devices.map((d) => (
            <option key={d.device_id} value={d.device_id}>
              {d.device_name} — {d.manufacturer} ({d.model})
            </option>
          ))}
        </select>
        <motion.button whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }} onClick={run} disabled={busy}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand to-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-brand/30 disabled:opacity-60">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {busy ? "Agents working… (~1–2 min)" : "Run the agent crew"}
        </motion.button>
      </div>

      {busy && (
        <div className="mt-6 flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-5 text-slate-500">
          <FileSearch className="h-5 w-5 animate-pulse text-brand" />
          The 5 agents are investigating on your local AI… this runs on your laptop, so give it a minute.
        </div>
      )}

      {result?.error && <div className="mt-6 rounded-xl bg-rose-50 p-4 text-rose-700">{result.error}</div>}

      {result && !result.error && (
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="mt-6 space-y-5">
          <div className="rounded-2xl border p-5" style={{ borderLeft: `6px solid ${statusColor(result.decision)}`, background: `${statusColor(result.decision)}11` }}>
            <div className="text-lg font-bold" style={{ color: statusColor(result.decision) }}>
              {result.decision.alert ? "🔴 " : result.decision.action === "Monitor" ? "🟡 " : "🟢 "}
              {result.decision.action}
            </div>
            <div className="mt-1 text-sm text-slate-600"><b>Risk:</b> {result.risk.level}</div>
            <div className="text-sm text-slate-600"><b>Why:</b> {result.decision.justification}</div>
            {result.decision.citations?.length > 0 && (
              <div className="mt-2 text-sm text-slate-600"><b>Evidence:</b> {result.decision.citations.join(", ")}</div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="mb-3 font-semibold text-slate-700">Investigation steps</h2>
            <div className="space-y-2">
              {result.trace.map((t, i) => (
                <motion.div key={i} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }}
                  className="flex items-start gap-3 rounded-lg bg-slate-50 p-3">
                  <span className="text-lg">{AGENT_ICON[t.agent] || "•"}</span>
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-700">{t.agent} Agent</div>
                    <div className="truncate text-xs text-slate-400">{JSON.stringify(t.output).slice(0, 120)}…</div>
                  </div>
                </motion.div>
              ))}
            </div>
            <div className="mt-3 text-xs text-slate-400">Critic revisions: {result.revisions}</div>
          </div>
        </motion.div>
      )}
    </div>
  );
}
