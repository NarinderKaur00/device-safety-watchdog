import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { AlertTriangle, Eye, CheckCircle2, Boxes } from "lucide-react";
import api from "../api.js";

const COLORS = { ALERT: "#e5484d", Monitor: "#f5a623", Clear: "#30a46c" };

function Kpi({ icon: Icon, label, value, color, delay }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay, duration: 0.3 }}
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="flex items-center justify-between">
        <span className="text-sm text-slate-500">{label}</span>
        <Icon className="h-5 w-5" style={{ color }} />
      </div>
      <div className="mt-2 text-3xl font-bold text-slate-800">{value}</div>
    </motion.div>
  );
}

export default function Overview() {
  const [fleet, setFleet] = useState(null);
  const [notes, setNotes] = useState([]);

  useEffect(() => {
    api.get("/fleet").then((r) => setFleet(r.data)).catch(() => setFleet({}));
    api.get("/notifications").then((r) => setNotes(r.data)).catch(() => {});
  }, []);

  function markRead() {
    api.post("/notifications/seen").then(() => setNotes([]));
  }

  if (!fleet) return <div className="text-slate-400">Loading…</div>;

  const vals = Object.values(fleet);
  const alerts = vals.filter((v) => v.alert).length;
  const monitor = vals.filter((v) => v.action === "Monitor").length;
  const clear = vals.length - alerts - monitor;
  const pie = [
    { name: "ALERT", value: alerts },
    { name: "Monitor", value: monitor },
    { name: "Clear", value: clear },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-800">Fleet Overview</h1>
      <p className="mb-6 text-slate-500">
        Hospital device safety against real FDA recall data.
      </p>

      {notes.length > 0 && (
        <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          className="mb-6 rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-amber-800">🔔 {notes.length} new notification(s)</span>
            <button onClick={markRead} className="text-sm font-medium text-amber-700 hover:underline">Mark read</button>
          </div>
          <ul className="mt-2 space-y-1 text-sm text-amber-700">
            {notes.slice(0, 5).map((n) => <li key={n.id}>• {n.message}</li>)}
          </ul>
        </motion.div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi icon={Boxes} label="Devices" value={vals.length} color="#2563eb" delay={0} />
        <Kpi icon={AlertTriangle} label="Alerts" value={alerts} color={COLORS.ALERT} delay={0.08} />
        <Kpi icon={Eye} label="Monitor" value={monitor} color={COLORS.Monitor} delay={0.16} />
        <Kpi icon={CheckCircle2} label="Clear" value={clear} color={COLORS.Clear} delay={0.24} />
      </div>

      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.3 }}
        className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h2 className="mb-4 font-semibold text-slate-700">Fleet status</h2>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={pie} dataKey="value" nameKey="name" innerRadius={70} outerRadius={110} paddingAngle={3}>
                {pie.map((e) => (
                  <Cell key={e.name} fill={COLORS[e.name]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="flex justify-center gap-6 text-sm">
          {pie.map((e) => (
            <span key={e.name} className="flex items-center gap-2 text-slate-600">
              <span className="h-3 w-3 rounded-full" style={{ background: COLORS[e.name] }} />
              {e.name} ({e.value})
            </span>
          ))}
        </div>
      </motion.div>
    </div>
  );
}
