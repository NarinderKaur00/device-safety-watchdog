import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Search } from "lucide-react";
import api from "../api.js";

function Badge({ v }) {
  if (!v) return <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">—</span>;
  if (v.alert)
    return <span className="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700">🔴 Alert</span>;
  if (v.action === "Monitor")
    return <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700">🟡 Monitor</span>;
  return <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700">🟢 Clear</span>;
}

export default function Devices() {
  const [devices, setDevices] = useState([]);
  const [fleet, setFleet] = useState({});
  const [q, setQ] = useState("");

  useEffect(() => {
    api.get("/devices").then((r) => setDevices(r.data));
    api.get("/fleet").then((r) => setFleet(r.data));
  }, []);

  const rows = useMemo(
    () =>
      devices.filter(
        (d) =>
          d.device_name.toLowerCase().includes(q.toLowerCase()) ||
          d.manufacturer.toLowerCase().includes(q.toLowerCase())
      ),
    [devices, q]
  );

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">Devices</h1>
      <p className="mb-4 text-slate-500">{devices.length} devices monitored.</p>

      <div className="relative mb-4 max-w-sm">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search devices…"
          className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
      </div>

      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
      >
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-500">
            <tr>
              <th className="px-4 py-3 font-medium">Device</th>
              <th className="px-4 py-3 font-medium">Manufacturer</th>
              <th className="px-4 py-3 font-medium">Department</th>
              <th className="px-4 py-3 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d, i) => (
              <motion.tr
                key={d.device_id}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: Math.min(i * 0.01, 0.4) }}
                className="border-t border-slate-100 hover:bg-slate-50"
              >
                <td className="px-4 py-3 font-medium text-slate-700">{d.device_name}</td>
                <td className="px-4 py-3 text-slate-500">{d.manufacturer}</td>
                <td className="px-4 py-3 text-slate-500">{d.department}</td>
                <td className="px-4 py-3"><Badge v={fleet[d.device_id]} /></td>
              </motion.tr>
            ))}
          </tbody>
        </table>
      </motion.div>
    </div>
  );
}
