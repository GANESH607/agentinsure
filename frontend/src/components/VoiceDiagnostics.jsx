import React from "react";
import { MicIcon, SendIcon, SpeakerIcon } from "./Icons";

export function VoiceDiagnostics({ apiBase, lastTraces = [] }) {
  const [voiceStatus, setVoiceStatus] = React.useState(null);
  const [testText, setTestText] = React.useState(
    "I am 34 years old, looking for health insurance with 2 dependents and budget 15000."
  );
  const [voiceResult, setVoiceResult] = React.useState(null);
  const [error, setError] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  const loadStatus = React.useCallback(async () => {
    try {
      const res = await fetch(`${apiBase}/orchestrator/voice-status`);
      if (res.ok) {
        setVoiceStatus(await res.json());
      }
    } catch {
      setVoiceStatus(null);
    }
  }, [apiBase]);

  React.useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  async function runVoiceTest(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${apiBase}/orchestrator/voice-test`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: "ui-voice-check", text: testText }),
      });
      if (!res.ok) throw new Error(`Voice test failed (${res.status})`);
      const data = await res.json();
      setVoiceResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function speakText(text) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }

  return (
    <div className="space-y-5 animate-fade-up">
      <div className="rounded-2xl border border-[#E8D8C8] bg-white/90 p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F5E7D6] text-[#8A5A32]">
              <MicIcon className="h-4 w-4" />
            </span>
            <div>
              <h3 className="text-base font-semibold text-[#231710]">
                Voice & Conversation Agent Status
              </h3>
              <p className="text-xs text-[#7D6652]">
                Verify NLU, Silero VAD, faster-whisper STT, and edge-tts availability
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadStatus}
            className="rounded-lg border border-[#DECAB6] bg-[#FAF4EC] px-3 py-1.5 text-xs font-medium text-[#5A3D28] hover:bg-[#F1E4D4]"
          >
            Refresh Status
          </button>
        </div>

        {voiceStatus ? (
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {[
              { label: "NLU & Attribute Extractor", ok: voiceStatus.nlu_ready },
              { label: "Text Fallback", ok: voiceStatus.text_fallback_ready },
              { label: "Silero VAD", ok: voiceStatus.vad_installed },
              { label: "faster-whisper STT", ok: voiceStatus.stt_installed },
              { label: "edge-tts Output", ok: voiceStatus.tts_installed },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-[#EADBC9] bg-[#FCF8F3] p-3"
              >
                <div className="text-xs font-medium text-[#5A4231]">{item.label}</div>
                <div
                  className={`mt-1.5 inline-flex items-center gap-1.5 text-xs font-semibold ${
                    item.ok ? "text-[#2F7A3E]" : "text-[#9E6A2A]"
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      item.ok ? "bg-[#389E4A]" : "bg-[#D9822B]"
                    }`}
                  />
                  {item.ok ? "Ready" : "Not Installed Locally"}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-xs text-[#8A6D55]">
            Connecting to backend <code>/api/v1/orchestrator/voice-status</code>...
          </div>
        )}

        <form onSubmit={runVoiceTest} className="mt-5 space-y-3">
          <label className="block text-xs font-medium text-[#5A4231]">
            Live Voice NLU & Intent Test
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              value={testText}
              onChange={(e) => setTestText(e.target.value)}
              className="flex-1 rounded-xl border border-[#DFCBB6] bg-[#FCF8F3] px-3.5 py-2 text-sm text-[#231710] outline-none focus:border-[#9C6B43]"
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl bg-[#5C3A21] px-4 py-2 text-sm font-medium text-white hover:bg-[#472B17] disabled:opacity-60"
            >
              <SendIcon className="h-4 w-4" />
              Test Voice Agent
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>
        )}

        {voiceResult && (
          <div className="mt-4 rounded-xl border border-[#E5D3BE] bg-[#FAF4EC] p-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[#231710]">
                Detected Intent: <span className="text-[#8A5A32]">{voiceResult.intent}</span>
              </span>
              <button
                type="button"
                onClick={() => speakText(voiceResult.reply_text)}
                className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-[11px] font-medium text-[#5C3A21] shadow-sm ring-1 ring-[#DECAB6]"
              >
                <SpeakerIcon className="h-3.5 w-3.5" />
                Speak Reply
              </button>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div className="rounded-lg bg-white px-2.5 py-1.5">
                Age: <strong>{voiceResult.extracted_attributes?.age ?? "—"}</strong>
              </div>
              <div className="rounded-lg bg-white px-2.5 py-1.5">
                Dependents: <strong>{voiceResult.extracted_attributes?.dependents ?? "—"}</strong>
              </div>
              <div className="rounded-lg bg-white px-2.5 py-1.5">
                Budget: <strong>{voiceResult.extracted_attributes?.budget ?? "—"}</strong>
              </div>
              <div className="rounded-lg bg-white px-2.5 py-1.5">
                Requirement:{" "}
                <strong>{voiceResult.extracted_attributes?.insurance_requirement ?? "—"}</strong>
              </div>
            </div>
            <p className="mt-2.5 text-[#4A3525]">Reply: {voiceResult.reply_text}</p>
          </div>
        )}
      </div>

      {lastTraces.length > 0 && (
        <div className="rounded-2xl border border-[#E8D8C8] bg-white/90 p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-[#231710]">
            Latest LangGraph ReAct Execution Traces
          </h3>
          <div className="space-y-2">
            {lastTraces.map((t) => (
              <div
                key={`${t.step}-${t.tool_name}`}
                className="flex items-center justify-between rounded-xl border border-[#EADBC9] bg-[#FCF8F3] px-3.5 py-2 text-xs"
              >
                <div>
                  <span className="font-semibold text-[#5C3A21]">
                    Step {t.step}: {t.tool_name}
                  </span>
                  <span className="ml-2 text-[#7D6652]">({t.duration_ms} ms)</span>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                    t.status === "success"
                      ? "bg-[#EEF7EE] text-[#2F7A3E]"
                      : "bg-amber-50 text-amber-800"
                  }`}
                >
                  {t.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
