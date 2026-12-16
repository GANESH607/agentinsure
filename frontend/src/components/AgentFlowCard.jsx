import React from "react";
import { DocIcon, SearchIcon, SparkleIcon } from "./Icons";

const STEPS = [
  { id: "analysis", label: "Query\nAnalysis", icon: SearchIcon },
  { id: "search", label: "Document\nSearch", icon: DocIcon },
  { id: "extraction", label: "Clause\nExtraction", icon: DocIcon },
  { id: "generation", label: "Response\nGeneration", icon: SparkleIcon },
];

export function AgentFlowCard({ activeStepIndex = 2, statusText = "Extracting relevant clauses from policy...", isBusy = false }) {
  return (
    <section className="relative overflow-hidden rounded-2xl border border-[#E8D8C8] bg-white/85 p-5 shadow-sm backdrop-blur-sm transition-shadow hover:shadow-md">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F5E7D6] text-[#9C6B43]">
            <SparkleIcon className="h-4 w-4" />
          </span>
          <h2 className="text-base font-semibold text-[#231710]">AI Agent Flow</h2>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEF7EE] px-2.5 py-0.5 text-xs font-medium text-[#2F7A3E] ring-1 ring-[#C7E5C8]">
          <span className={`h-2 w-2 rounded-full bg-[#389E4A] ${isBusy ? "animate-ping" : "animate-pulse"}`} />
          Live
        </span>
      </div>

      <div className="relative flex items-start justify-between gap-2 px-1 py-2">
        {STEPS.map((step, idx) => {
          const Icon = step.icon;
          const isCompleted = idx < activeStepIndex;
          const isCurrent = idx === activeStepIndex;
          return (
            <React.Fragment key={step.id}>
              <div className="flex flex-1 flex-col items-center text-center">
                <div className="relative">
                  <div
                    className={`flex h-12 w-12 items-center justify-center rounded-full border transition-all duration-300 ${
                      isCurrent
                        ? "animate-node-glow border-[#C9955B] bg-gradient-to-br from-[#FFF4E3] to-[#F3D7B3] text-[#7D4D27]"
                        : isCompleted
                        ? "border-[#DFC8B0] bg-[#FAF3EB] text-[#6B4226]"
                        : "border-[#E9DDD0] bg-[#FDFBF8] text-[#9A8470]"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  {(isCompleted || isCurrent) && (
                    <span className="absolute -bottom-0.5 -right-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-[#389E4A] text-[10px] font-bold text-white shadow">
                      ✓
                    </span>
                  )}
                </div>
                <span className="mt-2 whitespace-pre-line text-[11px] font-medium leading-tight text-[#4A3525]">
                  {step.label}
                </span>
              </div>

              {idx < STEPS.length - 1 && (
                <div className="mt-5 flex w-6 shrink-0 items-center justify-center">
                  <div className="h-0.5 w-full overflow-hidden rounded-full bg-[#E8D8C8]">
                    <div
                      className={`h-full w-full ${
                        idx < activeStepIndex ? "animate-flow-shimmer" : ""
                      }`}
                    />
                  </div>
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>

      {/* Live Waveform / Progress Pill */}
      <div className="mt-4 flex items-center gap-3 rounded-xl border border-[#EADBC9] bg-[#FAF4EC] px-3.5 py-2.5">
        <div className="flex h-5 items-center gap-0.5">
          <span className="animate-wave-1 h-4 w-1 rounded-full bg-[#A87549]" />
          <span className="animate-wave-2 h-4 w-1 rounded-full bg-[#C9955B]" />
          <span className="animate-wave-3 h-4 w-1 rounded-full bg-[#8B5A32]" />
          <span className="animate-wave-4 h-4 w-1 rounded-full bg-[#C9955B]" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-xs font-medium text-[#5A4231]">{statusText}</div>
          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#E8D8C8]">
            <div
              className="animate-flow-shimmer h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, ((activeStepIndex + 1) / STEPS.length) * 100)}%` }}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
