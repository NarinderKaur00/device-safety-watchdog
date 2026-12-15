import { useEffect, useState } from "react";
import { getUser } from "../api.js";
import api from "../api.js";

const STATUSES = ["Open", "Acknowledged", "In Progress", "Resolved"];

export default function TeamBoard() {
  const [devices, setDevices] = useState([]);
  const [fleet, setFleet] = useState({});
  const [rem, setRem] = useState({});
  const [saving, setSaving] = useState(null);

  async function load() {
    const [d, f, r] = await Promise.all([api.get("/devices"), api.get("/fleet"), api.get("/remediation")]);
    setDevices(d.data); setFleet(f.data); setRem(r.data);
  }
  useEffect(() => { load(); }, []);

  const needing = devices.filter((d) => fleet[d.device_id] && fleet[d.device_id].action !== "No action");

  async function update(device_id, patch) {
    const cur = rem[device_id] || {};
    const body = {
      device_id,
      status: patch.status ?? cur.status ?? "Open",
      assignee: patch.assignee ?? cur.assignee ?? "",
      notes: patch.notes ?? cur.notes ?? "",
      user: getUser()?.email || "api",
    };
    setSaving(device_id);
    await api.post("/remediation", body);
    setRem((p) => ({ ...p, [device_id]: body }));
    setSaving(null);
  }

  const counts = STATUSES.reduce((a, s) => ({ ...a, [s]: needing.filter((d) => (rem[d.device_id]?.status || "Open") === s).length }), {});

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">🧑‍⚕️ Team Remediation Board</h1>
      <p className="mb-4 text-slate-500">Shared tracker — work each flagged device to resolution.</p>

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {STATUSES.map((s) => (
          <div key={s} className="rounded-2xl border border-slate-200 bg-white p-4">
            <div className="text-sm text-slate-500">{s}</div>
            <div className="text-2xl font-bold text-slate-800">{counts[s]}</div>
          </div>
        ))}
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-500">
            <tr>
              <th className="px-4 py-3 font-medium">Device</th>
              <th className="px-4 py-3 font-medium">Severity</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium">Owner</th>
            </tr>
          </thead>
          <tbody>
            {needing.map((d) => {
              const v = fleet[d.device_id];
              const r = rem[d.device_id] || {};
              return (
                <tr key={d.device_id} className="border-t border-slate-100">
                  <td className="px-4 py-2.5 font-medium text-slate-700">{d.device_name}<span className="text-slate-400"> · {d.manufacturer}</span></td>
                  <td className="px-4 py-2.5">{v.alert ? "🔴 Alert" : "🟡 Monitor"}</td>
                  <td className="px-4 py-2.5">
                    <select value={r.status || "Open"} onChange={(e) => update(d.device_id, { status: e.target.value })}
                      className="rounded-lg border border-slate-200 px-2 py-1 text-xs">
                      {STATUSES.map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </td>
                  <td className="px-4 py-2.5">
                    <input defaultValue={r.assignee || ""} onBlur={(e) => update(d.device_id, { assignee: e.target.value })}
                      placeholder="assign…" className="w-28 rounded-lg border border-slate-200 px-2 py-1 text-xs" />
                    {saving === d.device_id && <span className="ml-2 text-xs text-slate-400">saving…</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-slate-400">Changes save to the shared database instantly (audit-logged).</p>
    </div>
  );
}
