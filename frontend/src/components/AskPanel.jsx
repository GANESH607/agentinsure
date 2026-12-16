import React from "react";
import { DocIcon, MicIcon, SendIcon, ShieldUmbrellaIcon, SpeakerIcon } from "./Icons";

export function AskPanel({
  messages,
  question,
  setQuestion,
  onAsk,
  busy,
  onVoiceTranscript,
}) {
  const [listening, setListening] = React.useState(false);
  const [voiceNote, setVoiceNote] = React.useState("");

  function toggleBrowserMic() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setVoiceNote("Browser SpeechRecognition unavailable — type or use Agent Flow tab.");
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setListening(true);
    setVoiceNote("Listening...");
    recognition.onresult = (event) => {
      const spoken = event.results[0][0].transcript;
      setQuestion(spoken);
      setListening(false);
      setVoiceNote(`Heard: "${spoken}"`);
      if (onVoiceTranscript) onVoiceTranscript(spoken);
    };
    recognition.onerror = () => {
      setListening(false);
      setVoiceNote("Mic capture cancelled or unavailable.");
    };
    recognition.onend = () => setListening(false);
    recognition.start();
  }

  function speakAnswer(text) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  }

  return (
    <aside className="flex h-full flex-col justify-between rounded-2xl border border-[#E8D8C8] bg-white/90 p-5 shadow-sm backdrop-blur-sm">
      <div>
        <div className="mb-4 flex items-center justify-between border-b border-[#EFE2D3] pb-3">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#3A2518] text-[#E6C396]">
              💬
            </span>
            <h2 className="text-base font-semibold text-[#231710]">Ask AgentInsure</h2>
          </div>
          <span className="rounded-full bg-[#FAF2E8] px-2.5 py-0.5 text-[11px] font-medium text-[#8A5A32]">
            Grounded RAG + ReAct
          </span>
        </div>

        {/* Conversation Feed */}
        <div className="max-h-[430px] space-y-4 overflow-y-auto pr-1">
          {messages.map((msg, idx) =>
            msg.role === "user" ? (
              <div key={idx} className="flex justify-end animate-fade-up">
                <div className="flex max-w-[85%] items-center gap-2 rounded-2xl rounded-tr-sm bg-[#F5ECE2] px-3.5 py-2.5 text-xs font-medium text-[#2C1D13] shadow-sm">
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[#DFC8B0] text-[10px]">
                    👤
                  </span>
                  <span>{msg.content}</span>
                </div>
              </div>
            ) : (
              <div key={idx} className="space-y-3 animate-fade-up">
                <div className="flex items-start gap-2.5">
                  <div className="mt-0.5 shrink-0">
                    <ShieldUmbrellaIcon className="h-8 w-8" />
                  </div>
                  <div className="flex-1 rounded-2xl rounded-tl-sm border border-[#EADBC9] bg-[#FCF8F3] p-3.5 text-xs leading-relaxed text-[#2F2117] shadow-sm">
                    <div className="whitespace-pre-wrap">{msg.content}</div>

                    {msg.recommendations && msg.recommendations.length > 0 && (
                      <div className="mt-3 space-y-2 border-t border-[#EADBC9] pt-2.5">
                        <div className="text-[11px] font-semibold text-[#7D4D27]">
                          Ranked Recommendations
                        </div>
                        {msg.recommendations.slice(0, 2).map((plan) => (
                          <div
                            key={plan.policy_id}
                            className="rounded-xl bg-white p-2.5 ring-1 ring-[#E6D4C1]"
                          >
                            <div className="flex items-center justify-between font-semibold text-[#231710]">
                              <span>
                                #{plan.rank} {plan.product_name || `Policy ${plan.policy_id}`}
                              </span>
                              <span className="rounded-full bg-[#EEF7EE] px-2 py-0.5 text-[10px] text-[#2F7A3E]">
                                Score {(plan.overall_score * 100).toFixed(0)}%
                              </span>
                            </div>
                            <p className="mt-1 text-[11px] text-[#6B5340]">{plan.explanation}</p>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="mt-2.5 flex items-center justify-between border-t border-[#EFE3D5] pt-2 text-[11px] text-[#7D6652]">
                      <span>
                        {msg.grounded ? "✓ Grounded in policy clauses" : "ℹ Reference response"}
                      </span>
                      <button
                        type="button"
                        onClick={() => speakAnswer(msg.content)}
                        className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 hover:bg-[#EFE2D3] hover:text-[#231710]"
                        title="Read answer aloud"
                      >
                        <SpeakerIcon className="h-3.5 w-3.5" />
                        Speak
                      </button>
                    </div>
                  </div>
                </div>

                {msg.citations && msg.citations.length > 0 && (
                  <div className="rounded-xl border border-[#EADBC9] bg-[#FBF6F0] p-3">
                    <div className="mb-2 flex items-center justify-between text-xs font-semibold text-[#3B2618]">
                      <span className="flex items-center gap-1.5">
                        <DocIcon className="h-3.5 w-3.5 text-[#8A5A32]" />
                        Sources
                      </span>
                      <span className="text-[11px] font-medium text-[#8A5A32]">
                        {msg.citations.length} cited
                      </span>
                    </div>
                    <div className="space-y-1.5">
                      {msg.citations.slice(0, 3).map((c, cIdx) => (
                        <div
                          key={`${c.chunk_id}-${cIdx}`}
                          className="flex items-center justify-between rounded-lg bg-white px-2.5 py-2 text-[11px] ring-1 ring-[#E8D8C8]"
                        >
                          <div className="min-w-0 truncate">
                            <span className="mr-1.5 rounded bg-red-100 px-1 py-0.5 text-[9px] font-bold text-red-700">
                              PDF
                            </span>
                            <span className="font-medium text-[#231710]">
                              {c.document_name || `Policy #${c.policy_id}`}
                            </span>
                            <span className="ml-1.5 text-[#7D6652]">
                              • Page {c.page_number ?? "-"} • Clause {c.clause_number || "-"}
                            </span>
                          </div>
                          <span className="ml-2 shrink-0 rounded-full bg-[#EEF7EE] px-2 py-0.5 text-[10px] font-semibold text-[#2F7A3E]">
                            Verified
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )
          )}
        </div>
      </div>

      {/* Input + Trust Footer */}
      <div className="mt-4 space-y-3">
        {voiceNote && (
          <div className="text-[11px] font-medium text-[#8A5A32]">{voiceNote}</div>
        )}
        <form
          onSubmit={onAsk}
          className="flex items-center gap-2 rounded-xl border border-[#DECAB6] bg-[#FCF8F3] p-1.5 shadow-inner focus-within:border-[#9C6B43]"
        >
          <button
            type="button"
            onClick={toggleBrowserMic}
            title="Speak your question"
            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition ${
              listening
                ? "animate-pulse bg-red-600 text-white"
                : "bg-[#EFE2D3] text-[#5C3A21] hover:bg-[#E4D1BC]"
            }`}
          >
            <MicIcon className="h-4 w-4" />
          </button>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask another question or say 'recommend family health plan'..."
            className="min-w-0 flex-1 bg-transparent px-1.5 text-xs text-[#231710] outline-none placeholder:text-[#9A8470]"
          />
          <button
            type="submit"
            disabled={busy}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#5C3A21] text-white transition hover:bg-[#3F2614] disabled:opacity-50"
          >
            <SendIcon className="h-4 w-4" />
          </button>
        </form>

        <div className="flex items-center justify-between rounded-xl bg-gradient-to-r from-[#2D1C12] to-[#523420] px-4 py-3 text-white shadow">
          <div>
            <div className="text-xs font-semibold text-[#F9EBD9]">
              Trusted. Transparent. Intelligent.
            </div>
            <div className="text-[10px] text-[#C9B29B]">
              Always backed by verifiable policy clauses and sources.
            </div>
          </div>
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#7A5030] text-xs font-bold text-[#FFE8CC]">
            →
          </span>
        </div>
      </div>
    </aside>
  );
}
