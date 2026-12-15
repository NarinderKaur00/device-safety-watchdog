import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { HeartPulse, Mail, Lock, ArrowRight, Loader2 } from "lucide-react";
import { auth, setSession } from "../api.js";

// Animated floating blobs for the background.
function Blobs() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      <motion.div
        className="absolute -top-24 -left-24 h-96 w-96 rounded-full bg-blue-400/30 blur-3xl"
        animate={{ y: [0, 30, 0], x: [0, 20, 0] }}
        transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
      />
      <motion.div
        className="absolute top-1/3 -right-24 h-96 w-96 rounded-full bg-indigo-400/30 blur-3xl"
        animate={{ y: [0, -40, 0], x: [0, -20, 0] }}
        transition={{ duration: 14, repeat: Infinity, ease: "easeInOut" }}
      />
      <motion.div
        className="absolute -bottom-24 left-1/3 h-96 w-96 rounded-full bg-sky-300/30 blur-3xl"
        animate={{ y: [0, -25, 0] }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" }}
      />
    </div>
  );
}

function Field({ icon: Icon, ...props }) {
  return (
    <div className="relative">
      <Icon className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
      <input
        {...props}
        className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-3 text-sm outline-none transition focus:border-brand focus:bg-white focus:ring-2 focus:ring-brand/20"
      />
    </div>
  );
}

export default function Login() {
  const nav = useNavigate();
  const [mode, setMode] = useState("login"); // login | signup | forgot
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("Biomed Engineer");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      if (mode === "login") {
        const { data } = await auth.login(email, password);
        setSession(data.token, data.user);
        nav("/");
      } else if (mode === "signup") {
        await auth.register(email, password, role);
        setMsg({ ok: true, text: "Account created — please sign in." });
        setMode("login");
      } else {
        await auth.reset(email, password);
        setMsg({ ok: true, text: "Password reset — please sign in." });
        setMode("login");
      }
    } catch (err) {
      setMsg({ ok: false, text: err?.response?.data?.detail || "Something went wrong." });
    } finally {
      setBusy(false);
    }
  }

  const titles = {
    login: "Welcome back",
    signup: "Create your account",
    forgot: "Reset your password",
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-gradient-to-br from-blue-50 via-slate-50 to-indigo-50 p-4">
      <Blobs />
      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="relative z-10 w-full max-w-md rounded-3xl border border-white/60 bg-white/80 p-8 shadow-card backdrop-blur-xl"
      >
        <div className="mb-6 text-center">
          <motion.div
            initial={{ scale: 0, rotate: -20 }}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ type: "spring", stiffness: 200, damping: 12, delay: 0.1 }}
            className="mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-brand to-indigo-600 shadow-lg shadow-brand/30"
          >
            <HeartPulse className="h-8 w-8 text-white" />
          </motion.div>
          <h1 className="text-xl font-bold text-slate-800">Device Safety Watchdog</h1>
          <p className="mt-1 text-sm text-slate-500">
            <AnimatePresence mode="wait">
              <motion.span
                key={mode}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2 }}
              >
                {titles[mode]}
              </motion.span>
            </AnimatePresence>
          </p>
        </div>

        <form onSubmit={submit} className="space-y-3">
          <Field
            icon={Mail}
            type="email"
            placeholder="you@hospital.org"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <AnimatePresence mode="popLayout">
            {mode !== "forgot" || true ? (
              <motion.div
                key="pw"
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
              >
                <Field
                  icon={Lock}
                  type="password"
                  placeholder={mode === "forgot" ? "New password" : "Password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </motion.div>
            ) : null}
          </AnimatePresence>

          {mode === "signup" && (
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 px-3 text-sm outline-none focus:border-brand focus:bg-white focus:ring-2 focus:ring-brand/20"
            >
              <option>Biomed Engineer</option>
              <option>Safety Officer</option>
              <option>Admin</option>
            </select>
          )}

          {msg && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              className={`rounded-lg px-3 py-2 text-sm ${
                msg.ok ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
              }`}
            >
              {msg.text}
            </motion.div>
          )}

          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand to-indigo-600 py-3 text-sm font-semibold text-white shadow-lg shadow-brand/30 transition disabled:opacity-60"
          >
            {busy ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <>
                {mode === "login" ? "Sign in" : mode === "signup" ? "Create account" : "Reset password"}
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </motion.button>
        </form>

        {/* Links BELOW the sign-in button (as requested) */}
        <div className="mt-4 space-y-2 text-center text-sm">
          {mode === "login" && (
            <>
              <button
                onClick={() => { setMode("forgot"); setMsg(null); }}
                className="block w-full text-slate-500 transition hover:text-brand"
              >
                Forgot password?
              </button>
              <div className="text-slate-500">
                New here?{" "}
                <button
                  onClick={() => { setMode("signup"); setMsg(null); }}
                  className="font-semibold text-brand hover:underline"
                >
                  Create an account
                </button>
              </div>
            </>
          )}
          {mode !== "login" && (
            <button
              onClick={() => { setMode("login"); setMsg(null); }}
              className="font-semibold text-brand hover:underline"
            >
              ← Back to sign in
            </button>
          )}
        </div>

        {mode === "login" && (
          <p className="mt-5 text-center text-xs text-slate-400">
            Demo: admin@hospital.org / admin123
          </p>
        )}
      </motion.div>
    </div>
  );
}
