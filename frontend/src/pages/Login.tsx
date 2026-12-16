import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login, register } from "../services/api";

export default function Login() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("engineer1");
  const [email, setEmail] = useState("engineer1@pv.io");
  const [password, setPassword] = useState("Password123");
  const [err, setErr] = useState("");
  const nav = useNavigate();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr("");
    try {
      if (mode === "register") await register(username, email, password);
      await login(username, password); nav("/");
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Login failed";
      setErr(msg);
    }
  };

  return (
    <div className="grid min-h-screen place-items-center bg-navy-950 px-4">
      <form onSubmit={submit} className="card w-full max-w-sm p-7 dark:bg-navy-900">
        <div className="mb-5 flex items-center gap-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-electric font-bold text-white">PV</span>
          <div>
            <div className="text-sm font-bold text-white">PV Fault Platform</div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">ML Diagnostics</div>
          </div>
        </div>
        <div className="mb-4 flex gap-1 rounded-lg bg-slate-100 p-1 dark:bg-navy-800">
          {(["login", "register"] as const).map((m) => (
            <button key={m} type="button" onClick={() => setMode(m)}
              className={`flex-1 rounded-md py-1.5 text-xs font-medium capitalize ${mode === m ? "bg-white text-electric shadow dark:bg-navy-700" : "text-slate-500"}`}>{m}</button>
          ))}
        </div>
        <Field label="Username" value={username} onChange={setUsername} />
        {mode === "register" && <Field label="Email" value={email} onChange={setEmail} type="email" />}
        <Field label="Password" value={password} onChange={setPassword} type="password" />
        {err && <div className="mb-3 text-xs text-red-400">{err}</div>}
        <button className="btn w-full justify-center">{mode === "login" ? "Sign in" : "Create account"}</button>
        <p className="mt-3 text-center text-[11px] text-slate-500">Demo: engineer1 / Password123</p>
      </form>
    </div>
  );
}

function Field({ label, value, onChange, type = "text" }: {
  label: string; value: string; onChange: (v: string) => void; type?: string;
}) {
  return (
    <label className="mb-3 block">
      <span className="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-electric dark:border-navy-700 dark:bg-navy-800 dark:text-white" />
    </label>
  );
}
