import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, ShieldCheck, Sun } from "lucide-react";
import { extractApiError } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../components/ui/Toast";

type Mode = "login" | "register";
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export default function Login() {
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("engineer1");
  const [email, setEmail] = useState("engineer1@pv.io");
  const [password, setPassword] = useState("Password123");
  const [err, setErr] = useState("");
  const [info, setInfo] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  const [searchParams] = useSearchParams();
  const nextPath = searchParams.get("next");
  const safeNext = nextPath && nextPath.startsWith("/") ? nextPath : "/";
  const { signIn, signUp } = useAuth();
  const toast = useToast();

  const switchMode = (m: Mode) => {
    setMode(m);
    setErr("");
    setInfo("");
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setInfo("");

    if (username.trim().length < 3) return setErr("Username must be at least 3 characters.");
    if (password.length < 8) return setErr("Password must be at least 8 characters.");
    if (mode === "register" && !EMAIL_RE.test(email)) return setErr("Please enter a valid email address.");

    setBusy(true);
    try {
      if (mode === "register") {
        await signUp(username.trim(), email.trim(), password);
        setInfo("Account created — signing in…");
      }
      await signIn(username.trim(), password);
      toast.success("Signed in", `Welcome back, ${username.trim()}`);
      nav(safeNext);
    } catch (error) {
      const msg = extractApiError(error, mode === "register" ? "Registration failed." : "Login failed.");
      setErr(msg);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-between bg-ivory-100 px-4 py-8">
      <div className="mx-auto w-full max-w-md">
        <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-charcoal-500 hover:text-forest-700">
          <ArrowLeft size={14} /> Back to Dashboard
        </Link>
      </div>

      <form onSubmit={submit} className="card-pad mx-auto w-full max-w-md p-7 shadow-elevated">
        <div className="mb-6 flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-forest-700 text-white shadow-sm">
            <Sun size={20} />
          </span>
          <div>
            <div className="text-base font-bold text-charcoal-900">HelioSignal PV</div>
            <div className="text-[11px] font-medium uppercase tracking-wider text-forest-600">
              Engineer Authentication
            </div>
          </div>
        </div>

        <div className="mb-5 flex gap-1 rounded-lg border border-ivory-300 bg-ivory-100 p-1">
          {(["login", "register"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => switchMode(m)}
              className={`flex-1 rounded-md py-1.5 text-xs font-semibold capitalize transition ${
                mode === m
                  ? "bg-white text-forest-700 shadow-sm"
                  : "text-charcoal-500 hover:text-charcoal-900"
              }`}
            >
              {m === "login" ? "Sign In" : "Create Account"}
            </button>
          ))}
        </div>

        <div className="space-y-3.5">
          <div>
            <label className="label">Username</label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="input"
              autoComplete="username"
            />
          </div>
          {mode === "register" && (
            <div>
              <label className="label">Email Address</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input"
                autoComplete="email"
              />
            </div>
          )}
          <div>
            <label className="label">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
          </div>
        </div>

        {err && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {err}
          </div>
        )}
        {info && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
            {info}
          </div>
        )}

        <button type="submit" disabled={busy} className="btn mt-5 w-full justify-center">
          <ShieldCheck size={16} />
          {busy ? "Authenticating…" : mode === "login" ? "Sign In" : "Create Engineer Account"}
        </button>

        <div className="mt-5 rounded-lg border border-ivory-300 bg-ivory-50 p-3 text-xs text-charcoal-500">
          <div className="font-semibold text-charcoal-700">Demo Engineer Account</div>
          <div className="mt-0.5 font-mono text-[11px]">
            Username: <span className="text-charcoal-900">engineer1</span> · Password:{" "}
            <span className="text-charcoal-900">Password123</span>
          </div>
        </div>
      </form>

      <div className="text-center text-xs text-charcoal-400">
        Read endpoints are public; JWT is required for dataset uploads, training, and inference writes.
      </div>
    </div>
  );
}
