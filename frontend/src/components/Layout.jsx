import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  HeartPulse, LayoutDashboard, Boxes, Search, Sparkles, BarChart3,
  FileText, Users, ScrollText, Activity, LogOut,
} from "lucide-react";
import { getUser, logout } from "../api.js";

const links = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/devices", label: "Devices", icon: Boxes },
  { to: "/investigate", label: "Investigate", icon: Search },
  { to: "/early-warning", label: "Early Warning", icon: Sparkles },
  { to: "/evaluation", label: "Evaluation", icon: BarChart3 },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/team", label: "Team Board", icon: Users },
  { to: "/audit", label: "Audit Log", icon: ScrollText },
  { to: "/observability", label: "Observability", icon: Activity },
];

export default function Layout() {
  const nav = useNavigate();
  const user = getUser();

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Sidebar */}
      <aside className="hidden w-64 flex-col border-r border-slate-200 bg-white p-4 md:flex">
        <div className="mb-8 flex items-center gap-2 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-indigo-600">
            <HeartPulse className="h-5 w-5 text-white" />
          </div>
          <div className="font-bold text-slate-800">Watchdog</div>
        </div>
        <nav className="space-y-1">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-brand/10 text-brand"
                    : "text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                }`
              }
            >
              <l.icon className="h-5 w-5" />
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto rounded-xl bg-slate-50 p-3">
          <div className="text-sm font-semibold text-slate-700">{user?.name}</div>
          <div className="text-xs text-slate-400">{user?.role}</div>
          <button
            onClick={() => { logout(); nav("/login"); }}
            className="mt-2 flex items-center gap-2 text-xs font-medium text-rose-500 hover:text-rose-600"
          >
            <LogOut className="h-4 w-4" /> Log out
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="mx-auto max-w-6xl p-6"
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  );
}
