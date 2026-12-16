import React from "react";
import { ShieldUmbrellaIcon } from "./Icons";

export function AuthPage({ apiBase, onAuthenticated }) {
  const [mode, setMode] = React.useState("login"); // "login" | "register" | "otp"
  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [otpCode, setOtpCode] = React.useState("");
  const [statusMsg, setStatusMsg] = React.useState("");
  const [errorMsg, setErrorMsg] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  async function handleLogin(e) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await fetch(`${apiBase}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = await res.json();
      if (!res.ok) {
        const msg = body.error?.message || body.detail || "Sign in failed";
        if (res.status === 403) {
          setMode("otp");
          setStatusMsg("Your email is not verified yet. Enter your OTP or resend a new code.");
        }
        throw new Error(msg);
      }
      onAuthenticated(body.access_token, body.user);
    } catch (err) {
      setErrorMsg(err instanceof TypeError ? `Cannot reach backend at ${apiBase}` : err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRegister(e) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await fetch(`${apiBase}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      const body = await res.json();
      if (!res.ok) {
        throw new Error(body.error?.message || body.detail || "Registration failed");
      }
      setMode("otp");
      setStatusMsg(
        body.dev_otp
          ? `${body.message} (Dev OTP: ${body.dev_otp})`
          : "A 6-digit verification OTP has been sent to your email via SMTP."
      );
    } catch (err) {
      setErrorMsg(err instanceof TypeError ? `Cannot reach backend at ${apiBase}` : err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOtp(e) {
    e.preventDefault();
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await fetch(`${apiBase}/auth/verify-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, otp_code: otpCode.trim() }),
      });
      const body = await res.json();
      if (!res.ok) {
        throw new Error(body.error?.message || body.detail || "OTP verification failed");
      }
      onAuthenticated(body.access_token, body.user);
    } catch (err) {
      setErrorMsg(err instanceof TypeError ? `Cannot reach backend at ${apiBase}` : err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleResendOtp() {
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await fetch(`${apiBase}/auth/resend-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const body = await res.json();
      if (!res.ok) {
        throw new Error(body.error?.message || body.detail || "Could not resend OTP");
      }
      setStatusMsg(
        body.dev_otp
          ? `${body.message} (Dev OTP: ${body.dev_otp})`
          : "A new 6-digit OTP has been sent to your email."
      );
    } catch (err) {
      setErrorMsg(err instanceof TypeError ? `Cannot reach backend at ${apiBase}` : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F9F4EE] p-4 sm:p-8">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-[#E7D6C4] bg-white/90 shadow-xl backdrop-blur-sm lg:grid-cols-12 animate-fade-up">
        {/* Left Visual Hero Panel matching Main Page */}
        <div className="relative flex flex-col justify-between overflow-hidden bg-gradient-to-br from-[#2B1B12] via-[#3A2417] to-[#1A0F09] p-8 text-[#FFF8EE] lg:col-span-6">
          <img
            src="/hero-shield.jpg"
            alt="AgentInsure Advisory"
            className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-35"
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#1A0F09] via-[#2B1B12]/70 to-transparent" />

          <div className="relative z-10 flex items-center gap-3">
            <div className="animate-float-slow flex h-12 w-12 items-center justify-center rounded-2xl bg-[#3D271A]/90 shadow-lg ring-1 ring-[#C9955B]/40">
              <ShieldUmbrellaIcon className="h-8 w-8" />
            </div>
            <div>
              <div className="text-xl font-bold tracking-tight">
                Agent<span className="text-[#D9A76C]">Insure</span>
              </div>
              <div className="text-xs text-[#CBB6A0]">AI-Powered Insurance Advisory</div>
            </div>
          </div>

          <div className="relative z-10 my-10">
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#D9A76C]">
              <span>Secure Access</span>
              <span className="h-px w-10 bg-[#9C6B43]" />
            </div>
            <h1 className="font-display text-3xl font-bold leading-tight sm:text-4xl">
              Your <span className="text-[#E6C396]">AI</span> Insurance
              <br />
              Advisory Partner
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-[#DFCEBC]">
              Sign in or verify your account with Email OTP to upload policy documents,
              search grounded clauses, and interact with our multi-agent RAG system.
            </p>
          </div>

          <div className="relative z-10 rounded-2xl border border-[#6E492D]/50 bg-[#2A1B12]/80 px-4 py-3 text-xs text-[#DFCEBC]">
            Trusted. Transparent. Intelligent. Protected by SMTP OTP verification.
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="flex flex-col justify-center bg-[#FBF7F2] p-7 sm:p-10 lg:col-span-6">
          <div className="mb-6 flex rounded-xl border border-[#E5D3BE] bg-[#F3E9DD] p-1">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setErrorMsg("");
                setStatusMsg("");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                mode === "login"
                  ? "bg-gradient-to-r from-[#5C3A21] to-[#3B2416] text-white shadow"
                  : "text-[#5A4231] hover:text-[#231710]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setErrorMsg("");
                setStatusMsg("");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                mode === "register" || mode === "otp"
                  ? "bg-gradient-to-r from-[#5C3A21] to-[#3B2416] text-white shadow"
                  : "text-[#5A4231] hover:text-[#231710]"
              }`}
            >
              Create Account
            </button>
          </div>

          {errorMsg && (
            <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700 animate-fade-up">
              {errorMsg}
            </div>
          )}
          {statusMsg && (
            <div className="mb-4 rounded-xl border border-[#DFC8B0] bg-[#FFF8EE] px-3.5 py-2.5 text-xs font-medium text-[#6B4226] animate-fade-up">
              {statusMsg}
            </div>
          )}

          {mode === "login" && (
            <form onSubmit={handleLogin} className="space-y-4 animate-fade-up">
              <div>
                <h2 className="font-display text-2xl font-bold text-[#231710]">Welcome back</h2>
                <p className="mt-1 text-xs text-[#7D6652]">
                  Enter your credentials to access your AgentInsure workspace.
                </p>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-3.5 py-2.5 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-3.5 py-2.5 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-gradient-to-r from-[#5C3A21] to-[#3B2416] py-2.5 text-sm font-semibold text-white shadow transition hover:opacity-95 disabled:opacity-60"
              >
                {busy ? "Signing in..." : "Sign In"}
              </button>
            </form>
          )}

          {mode === "register" && (
            <form onSubmit={handleRegister} className="space-y-4 animate-fade-up">
              <div>
                <h2 className="font-display text-2xl font-bold text-[#231710]">Create account</h2>
                <p className="mt-1 text-xs text-[#7D6652]">
                  We will send a 6-digit verification OTP to your email via SMTP.
                </p>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">Full Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Enter your full name"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-3.5 py-2.5 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-3.5 py-2.5 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">
                  Password (min 8 characters)
                </label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-3.5 py-2.5 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-gradient-to-r from-[#5C3A21] to-[#3B2416] py-2.5 text-sm font-semibold text-white shadow transition hover:opacity-95 disabled:opacity-60"
              >
                {busy ? "Sending OTP..." : "Register & Send OTP"}
              </button>
            </form>
          )}

          {mode === "otp" && (
            <form onSubmit={handleVerifyOtp} className="space-y-4 animate-fade-up">
              <div>
                <h2 className="font-display text-2xl font-bold text-[#231710]">Verify Email OTP</h2>
                <p className="mt-1 text-xs text-[#7D6652]">
                  Enter the 6-digit code sent to <strong>{email}</strong>.
                </p>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#4A3525]">
                  6-Digit OTP Code
                </label>
                <input
                  type="text"
                  required
                  maxLength={6}
                  pattern="\d{6}"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ""))}
                  placeholder="123456"
                  className="w-full rounded-xl border border-[#DFCBB6] bg-white px-4 py-3 text-center text-lg font-bold tracking-[0.4em] text-[#231710] outline-none focus:border-[#9C6B43]"
                />
              </div>
              <button
                type="submit"
                disabled={busy || otpCode.length !== 6}
                className="w-full rounded-xl bg-gradient-to-r from-[#5C3A21] to-[#3B2416] py-2.5 text-sm font-semibold text-white shadow transition hover:opacity-95 disabled:opacity-60"
              >
                {busy ? "Verifying..." : "Verify & Enter Workspace"}
              </button>
              <div className="flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={handleResendOtp}
                  disabled={busy}
                  className="font-medium text-[#8A5A32] hover:underline"
                >
                  Resend OTP
                </button>
                <button
                  type="button"
                  onClick={() => setMode("register")}
                  className="text-[#7D6652] hover:underline"
                >
                  Change email
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
