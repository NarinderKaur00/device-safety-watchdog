import { useEffect, useState } from "react";
import { getUser } from "../api.js";
import api from "../api.js";

export default function AuditLog() {
  const [rows, setRows] = useState([]);
  const [stats, setStats] = useState(null);
  const role = getUser()?.role;

  useEffect(() => {
    if (role === "Admin" || role === "Safety Officer") {
      api.get("/audit?limit=300").then((r) => setRows(r.data));
      api.get("/health").then((r) => setStats(r.data));
    }
  }, [role]);

  if (role !== "Admin" && role !== "Safety Officer") {
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-amber-700">
        🔒 The audit log is visible to <b>Admins</b> and <b>Safety Officers</b> only.
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">🗂️ Audit Log</h1>
      <p className="mb-4 text-slate-500">Every action, recorded in the system database.</p>

      {stats && (
        <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[["Devices", stats.devices], ["Users", stats.users], ["Verdicts", stats.verdicts], ["Audit entries", stats.audit]].map(([l, v]) => (
            <div key={l} className="rounded-2xl border border-slate-200 bg-white p-4">
              <div className="text-sm text-slate-500">{l}</div>
              <div className="text-2xl font-bold text-slate-800">{v}</div>
            </div>
          ))}
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-500">
            <tr><th className="px-4 py-3 font-medium">Time</th><th className="px-4 py-3 font-medium">User</th><th className="px-4 py-3 font-medium">Action</th><th className="px-4 py-3 font-medium">Detail</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t border-slate-100">
                <td className="px-4 py-2 text-slate-400">{r.ts}</td>
                <td className="px-4 py-2 text-slate-600">{r.user}</td>
                <td className="px-4 py-2 font-medium text-slate-700">{r.action}</td>
                <td className="px-4 py-2 text-slate-500">{r.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
