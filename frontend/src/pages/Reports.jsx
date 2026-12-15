import { useEffect, useState } from "react";
import { Loader2, Download } from "lucide-react";
import api from "../api.js";
import Markdown from "../components/Markdown.jsx";

async function downloadPdf(markdown, filename) {
  const res = await api.post("/pdf", { markdown, filename }, { responseType: "blob" });
  const url = URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

export default function Reports() {
  const [tab, setTab] = useState("device");
  const [devices, setDevices] = useState([]);
  const [sel, setSel] = useState("");
  const [md, setMd] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/devices").then((r) => { setDevices(r.data); if (r.data[0]) setSel(r.data[0].device_id); });
  }, []);

  async function genDevice() {
    const device = devices.find((d) => d.device_id === sel);
    setBusy(true); setMd("");
    try { const { data } = await api.post("/report/device", device); setMd(data.markdown); }
    finally { setBusy(false); }
  }
  async function genFleet() {
    setBusy(true); setMd("");
    try { const { data } = await api.get("/report/fleet"); setMd(data.markdown); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">📄 Reports</h1>
      <p className="mb-4 text-slate-500">Generate a safety report and download it as PDF.</p>

      <div className="mb-4 flex gap-2">
        {["device", "fleet"].map((t) => (
          <button key={t} onClick={() => { setTab(t); setMd(""); }}
            className={`rounded-xl px-4 py-2 text-sm font-medium ${tab === t ? "bg-brand text-white" : "bg-white text-slate-500 border border-slate-200"}`}>
            {t === "device" ? "Device report" : "Fleet report"}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {tab === "device" && (
          <select value={sel} onChange={(e) => setSel(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm">
            {devices.map((d) => <option key={d.device_id} value={d.device_id}>{d.device_name} — {d.manufacturer}</option>)}
          </select>
        )}
        <button onClick={tab === "device" ? genDevice : genFleet} disabled={busy}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand to-indigo-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />}
          {busy ? "Generating…" : "Generate report"}
        </button>
        {md && (
          <button onClick={() => downloadPdf(md, `${tab}_report.pdf`)}
            className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700">
            <Download className="h-4 w-4" /> Download PDF
          </button>
        )}
      </div>

      {busy && tab === "device" && <p className="mt-4 text-sm text-slate-400">Running the full analysis (~1–2 min)…</p>}
      {md && (
        <div className="mt-5 rounded-2xl border border-slate-200 bg-white p-6">
          <Markdown text={md} />
        </div>
      )}
    </div>
  );
}
