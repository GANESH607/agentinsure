import React from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { Sidebar } from "./components/Sidebar";
import { AgentFlowCard } from "./components/AgentFlowCard";
import { AskPanel } from "./components/AskPanel";
import { VoiceDiagnostics } from "./components/VoiceDiagnostics";
import { AuthPage } from "./components/AuthPage";
import {
  BellIcon,
  ChartIcon,
  DocIcon,
  SearchIcon,
  UploadCloudIcon,
} from "./components/Icons";

const POPULAR_SEARCHES = [
  "Maternity Coverage",
  "Pre-existing Diseases",
  "Room Rent",
];

function App() {
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
  const [authToken, setAuthToken] = React.useState(() => localStorage.getItem("agentinsure_token") || "");
  const [currentUser, setCurrentUser] = React.useState(null);
  const [authChecking, setAuthChecking] = React.useState(true);
  const [activeTab, setActiveTab] = React.useState("workspace");
  const [systemOnline, setSystemOnline] = React.useState(false);
  const [documents, setDocuments] = React.useState([]);
  const [insurer, setInsurer] = React.useState("Agent Insure");
  const [productName, setProductName] = React.useState("Complete Health Shield");
  const [insuranceType, setInsuranceType] = React.useState("health");
  const [file, setFile] = React.useState(null);
  const [dragActive, setDragActive] = React.useState(false);
  const [query, setQuery] = React.useState("");
  const [searchResults, setSearchResults] = React.useState([]);
  const [question, setQuestion] = React.useState("");
  const [messages, setMessages] = React.useState([
    {
      role: "user",
      content: "What is covered during hospitalization?",
    },
    {
      role: "assistant",
      content:
        "During hospitalization, eligible in-patient expenses are covered after a valid cashless or reimbursement claim:\n• Room rent and boarding expenses (subject to policy limits)\n• Medical treatment costs (surgeon, medicines, diagnostics)\n• ICU charges (if required)\n\nAsk a live question or upload a policy PDF to inspect exact clauses.",
      grounded: true,
      citations: [],
    },
  ]);
  const [flowStep, setFlowStep] = React.useState(2);
  const [flowText, setFlowText] = React.useState("Extracting relevant clauses from policy...");
  const [lastTraces, setLastTraces] = React.useState([]);
  const [queriesCount, setQueriesCount] = React.useState(842);
  const [avgMs, setAvgMs] = React.useState(1420);
  const [bannerNote, setBannerNote] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  const loadHealthAndDocs = React.useCallback(async () => {
    try {
      const [healthRes, docsRes] = await Promise.all([
        fetch(`${apiBase}/health`),
        fetch(`${apiBase}/documents`),
      ]);
      setSystemOnline(healthRes.ok);
      if (docsRes.ok) {
        setDocuments(await docsRes.json());
      }
    } catch {
      setSystemOnline(false);
    }
  }, [apiBase]);

  React.useEffect(() => {
    let active = true;
    async function verifyToken() {
      if (!authToken) {
        if (active) setAuthChecking(false);
        return;
      }
      try {
        const res = await fetch(`${apiBase}/auth/me`, {
          headers: { Authorization: `Bearer ${authToken}` },
        });
        if (!res.ok) throw new Error("Session expired");
        const user = await res.json();
        if (active) setCurrentUser(user);
      } catch {
        localStorage.removeItem("agentinsure_token");
        if (active) {
          setAuthToken("");
          setCurrentUser(null);
        }
      } finally {
        if (active) setAuthChecking(false);
      }
    }
    verifyToken();
    return () => {
      active = false;
    };
  }, [apiBase, authToken]);

  React.useEffect(() => {
    if (currentUser) {
      loadHealthAndDocs();
    }
  }, [currentUser, loadHealthAndDocs]);

  function handleAuthenticated(token, user) {
    localStorage.setItem("agentinsure_token", token);
    setAuthToken(token);
    setCurrentUser(user);
  }

  function handleLogout() {
    localStorage.removeItem("agentinsure_token");
    setAuthToken("");
    setCurrentUser(null);
  }

  async function uploadDocument(selectedFile) {
    const targetFile = selectedFile || file;
    if (!targetFile) {
      setBannerNote("Select a PDF file first.");
      return;
    }
    setBusy(true);
    setBannerNote("");
    setFlowStep(1);
    setFlowText(`Ingesting ${targetFile.name} into clause index...`);
    try {
      const form = new FormData();
      form.append("file", targetFile);
      form.append("insurer", insurer);
      form.append("product_name", productName);
      form.append("insurance_type", insuranceType);
      const response = await fetch(`${apiBase}/documents/upload`, {
        method: "POST",
        body: form,
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(body.detail || body.error?.message || "Upload failed");
      }
      setFlowStep(3);
      setFlowText(`Indexed ${body.chunks_created} clauses from ${body.filename}`);
      setBannerNote(`Uploaded ${body.filename}: ${body.chunks_created} chunks created.`);
      setFile(null);
      await loadHealthAndDocs();
    } catch (error) {
      if (error instanceof TypeError) {
        setBannerNote(`Cannot reach backend API at ${apiBase}. Make sure FastAPI is running on port 8000.`);
      } else {
        setBannerNote(error.message);
      }
    } finally {
      setBusy(false);
    }
  }

  async function runSearch(searchTerm) {
    const activeQuery = (searchTerm ?? query).trim();
    if (!activeQuery) return;
    setQuery(activeQuery);
    setBusy(true);
    setBannerNote("");
    setFlowStep(1);
    setFlowText(`Searching clauses for "${activeQuery}"...`);
    try {
      const response = await fetch(`${apiBase}/retrieval/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: activeQuery, top_k: 4 }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Search failed");
      setSearchResults(body.results || []);
      setFlowStep(2);
      setFlowText(`Found ${body.results?.length || 0} relevant policy clauses.`);
    } catch (error) {
      if (error instanceof TypeError) {
        setBannerNote(`Cannot reach backend API at ${apiBase}. Make sure FastAPI is running on port 8000.`);
      } else {
        setBannerNote(error.message);
      }
    } finally {
      setBusy(false);
    }
  }

  async function askAgentInsure(event, overrideText) {
    if (event) event.preventDefault();
    const prompt = (overrideText ?? question).trim();
    if (!prompt) return;

    setMessages((prev) => [...prev, { role: "user", content: prompt }]);
    setQuestion("");
    setBusy(true);
    setBannerNote("");
    setFlowStep(0);
    setFlowText("Analyzing customer intent & attributes...");

    const t0 = performance.now();
    try {
      setTimeout(() => {
        setFlowStep(1);
        setFlowText("Searching policy documents & vector index...");
      }, 250);

      // Use Stage 2 grounded Q&A for direct policy questions, or Stage 4 orchestrator for recommendations/callbacks
      const lower = prompt.toLowerCase();
      const useOrchestrator =
        lower.includes("recommend") ||
        lower.includes("family") ||
        lower.includes("callback") ||
        lower.includes("renew") ||
        lower.includes("claim");

      let replyMsg;
      if (useOrchestrator) {
        const res = await fetch(`${apiBase}/orchestrator/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_key: "web-workspace", text: prompt }),
        });
        const body = await res.json();
        if (!res.ok) throw new Error(body.detail || body.error?.message || "Orchestrator failed");
        setLastTraces(body.traces || []);
        setFlowStep(3);
        setFlowText(`Completed via ${body.intent} (${body.evaluation_action})`);
        replyMsg = {
          role: "assistant",
          content: body.answer,
          grounded: body.grounded,
          recommendations: body.recommendations || [],
          citations: (body.supporting_clauses || []).map((c) => ({
            policy_id: c.policy_id,
            chunk_id: c.chunk_id,
            clause_number: c.clause_number,
            page_number: c.page_number,
            document_name: `Policy #${c.policy_id}`,
          })),
        };
      } else {
        const res = await fetch(`${apiBase}/questions/ask`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: prompt, top_k: 4 }),
        });
        const body = await res.json();
        if (!res.ok) throw new Error(body.detail || body.error?.message || "Question failed");
        setFlowStep(3);
        setFlowText("Response grounded and verified with clause citations.");
        replyMsg = {
          role: "assistant",
          content: body.answer,
          grounded: body.grounded,
          citations: body.citations || [],
        };
      }

      setMessages((prev) => [...prev, replyMsg]);
      setQueriesCount((q) => q + 1);
      setAvgMs(Math.round(performance.now() - t0));
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Unable to reach backend (${error.message}). Verify the FastAPI server is running on port 8000.`,
          grounded: false,
          citations: [],
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  if (authChecking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F9F4EE] text-sm font-medium text-[#5C3A21]">
        Verifying AgentInsure session...
      </div>
    );
  }

  if (!currentUser) {
    return <AuthPage apiBase={apiBase} onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="flex min-h-screen bg-[#F9F4EE] text-[#231710]">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        user={currentUser}
        onLogout={handleLogout}
      />

      <main className="flex-1 overflow-y-auto px-5 py-5 lg:px-7">
        {/* Hero Banner */}
        <header className="relative mb-5 overflow-hidden rounded-3xl border border-[#E7D6C4] bg-[#FBF6F0] shadow-sm">
          <img
            src="/hero-shield.jpg"
            alt="AgentInsure Shield"
            className="pointer-events-none absolute inset-y-0 right-0 h-full w-full object-cover object-right opacity-90 sm:w-2/3"
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#FBF6F0] via-[#FBF6F0]/90 to-transparent" />

          <div className="relative z-10 flex flex-col justify-between gap-4 p-6 lg:flex-row lg:items-start">
            <div className="max-w-xl">
              <div className="mb-1.5 flex items-center gap-3 text-xs font-semibold tracking-wide text-[#8A5A32]">
                <span>AgentInsure</span>
                <span className="h-px w-12 bg-[#D3B99E]" />
              </div>
              <h1 className="font-display text-3xl font-bold leading-tight text-[#231710] sm:text-4xl">
                Your <span className="text-[#9C6B43]">AI</span> Insurance
                <br />
                Advisory Partner
              </h1>
              <p className="mt-2.5 text-sm text-[#5A4433]">
                Upload policies, ask questions, and get accurate, grounded answers
                with our multi-agent RAG system.
              </p>
            </div>

            <div className="flex items-center gap-2.5 self-end lg:self-start">
              <button
                type="button"
                onClick={loadHealthAndDocs}
                className="inline-flex items-center gap-2 rounded-full border border-[#DECAB6] bg-white/90 px-3.5 py-1.5 text-xs font-medium text-[#2F2117] shadow-sm backdrop-blur"
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    systemOnline ? "animate-pulse bg-[#389E4A]" : "bg-amber-500"
                  }`}
                />
                {systemOnline ? "System Online" : "Backend Offline"}
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("agent-flow")}
                title="Check Voice & Agent Flow"
                className="flex h-8 w-8 items-center justify-center rounded-full border border-[#DECAB6] bg-white/90 text-[#5C3A21] shadow-sm hover:bg-[#FAF2E8]"
              >
                <BellIcon className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        {bannerNote && (
          <div className="mb-4 rounded-xl border border-[#DFC8B0] bg-[#FFF8EE] px-4 py-2.5 text-xs font-medium text-[#6B4226] animate-fade-up">
            {bannerNote}
          </div>
        )}

        {activeTab === "agent-flow" || activeTab === "settings" ? (
          <VoiceDiagnostics apiBase={apiBase} lastTraces={lastTraces} />
        ) : activeTab === "documents" ? (
          <section className="rounded-2xl border border-[#E8D8C8] bg-white/90 p-5 shadow-sm animate-fade-up">
            <h2 className="mb-4 text-base font-semibold text-[#231710]">
              Ingested Policy Documents ({documents.length})
            </h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="rounded-xl border border-[#EADBC9] bg-[#FCF8F3] p-4"
                >
                  <div className="font-semibold text-[#231710]">{doc.filename}</div>
                  <div className="mt-1 text-xs text-[#7D6652]">
                    {doc.insurer || "Insurer"} • {doc.product_name || "Policy"}
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-[#5C3A21]">
                    <span>
                      {doc.page_count ?? 0} pages • {doc.chunk_count} chunks
                    </span>
                    <span className="rounded-full bg-[#EEF7EE] px-2 py-0.5 text-[#2F7A3E]">
                      {doc.processing_status}
                    </span>
                  </div>
                </div>
              ))}
              {documents.length === 0 && (
                <p className="text-xs text-[#7D6652]">No documents ingested yet.</p>
              )}
            </div>
          </section>
        ) : (
          /* Main Workspace Bento Grid matching the mockup */
          <div className="grid gap-5 xl:grid-cols-12">
            {/* Left + Center Column */}
            <div className="space-y-5 xl:col-span-8">
              <div className="grid gap-5 md:grid-cols-2">
                {/* Upload Policy Documents */}
                <section className="rounded-2xl border border-[#E8D8C8] bg-white/85 p-5 shadow-sm backdrop-blur-sm transition-shadow hover:shadow-md">
                  <div className="mb-3 flex items-center gap-2.5">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F5E7D6] text-[#8A5A32]">
                      <UploadCloudIcon className="h-4 w-4" />
                    </span>
                    <div>
                      <h2 className="text-base font-semibold text-[#231710]">
                        Upload Policy Documents
                      </h2>
                      <p className="text-[11px] text-[#7D6652]">
                        Drag & drop your PDF files or choose manually
                      </p>
                    </div>
                  </div>

                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragActive(true);
                    }}
                    onDragLeave={() => setDragActive(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragActive(false);
                      const dropped = e.dataTransfer.files?.[0];
                      if (dropped) {
                        setFile(dropped);
                        uploadDocument(dropped);
                      }
                    }}
                    className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-5 text-center transition ${
                      dragActive
                        ? "border-[#9C6B43] bg-[#FAF0E4]"
                        : "border-[#DFCBB6] bg-[#FCF8F3]"
                    }`}
                  >
                    <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-[#E8D8C8]">
                      <DocIcon className="h-5 w-5 text-[#9C6B43]" />
                    </div>
                    <p className="text-xs font-medium text-[#4A3525]">
                      {file ? file.name : "Drop your files here"}
                    </p>
                    <span className="my-1 text-[11px] text-[#8A7360]">or</span>
                    <label className="cursor-pointer rounded-xl bg-[#5C3A21] px-4 py-2 text-xs font-medium text-white shadow transition hover:bg-[#422815]">
                      Choose Files
                      <input
                        type="file"
                        accept=".pdf,application/pdf"
                        className="hidden"
                        onChange={(e) => {
                          const picked = e.target.files?.[0];
                          if (picked) {
                            setFile(picked);
                            uploadDocument(picked);
                          }
                        }}
                      />
                    </label>
                    <p className="mt-2.5 text-[10px] text-[#8A7360]">
                      Supported: PDF • Max size: 10MB per file
                    </p>
                  </div>
                </section>

                {/* Animated AI Agent Flow */}
                <AgentFlowCard
                  activeStepIndex={flowStep}
                  statusText={flowText}
                  isBusy={busy}
                />
              </div>

              {/* Search Clauses */}
              <section className="rounded-2xl border border-[#E8D8C8] bg-white/85 p-5 shadow-sm backdrop-blur-sm">
                <div className="mb-3 flex items-center gap-2">
                  <SearchIcon className="h-4 w-4 text-[#8A5A32]" />
                  <h2 className="text-base font-semibold text-[#231710]">Search Clauses</h2>
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    runSearch();
                  }}
                  className="flex gap-2.5"
                >
                  <div className="flex flex-1 items-center gap-2 rounded-xl border border-[#DFCBB6] bg-[#FCF8F3] px-3.5 py-2 focus-within:border-[#9C6B43]">
                    <SearchIcon className="h-4 w-4 text-[#9A8470]" />
                    <input
                      type="text"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="Search for clauses, e.g. maternity coverage, pre-existing conditions..."
                      className="w-full bg-transparent text-xs text-[#231710] outline-none placeholder:text-[#9A8470]"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-xl bg-[#5C3A21] px-5 py-2 text-xs font-semibold text-white shadow transition hover:bg-[#422815] disabled:opacity-50"
                  >
                    Search
                  </button>
                </form>

                <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="font-medium text-[#7D6652]">Popular Searches:</span>
                  {POPULAR_SEARCHES.map((term) => (
                    <button
                      key={term}
                      type="button"
                      onClick={() => runSearch(term)}
                      className="rounded-full border border-[#E3D0BC] bg-[#FAF4EC] px-3 py-1 font-medium text-[#5A3D28] transition hover:bg-[#EFE0CE]"
                    >
                      {term}
                    </button>
                  ))}
                </div>

                {searchResults.length > 0 && (
                  <div className="mt-4 grid gap-2.5 sm:grid-cols-2 animate-fade-up">
                    {searchResults.map((item) => (
                      <div
                        key={item.chunk_id}
                        className="rounded-xl border border-[#EADBC9] bg-[#FCF8F3] p-3 text-xs"
                      >
                        <div className="mb-1 flex items-center justify-between font-semibold text-[#5C3A21]">
                          <span>
                            Page {item.page_number ?? "-"} • Clause {item.clause_number || "-"}
                          </span>
                          <span className="rounded-full bg-[#EEF7EE] px-2 py-0.5 text-[10px] text-[#2F7A3E]">
                            {(item.similarity_score * 100).toFixed(0)}% Match
                          </span>
                        </div>
                        <p className="line-clamp-3 text-[11px] text-[#4A3525]">
                          {item.chunk_text}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Quick Insights */}
              <section className="rounded-2xl border border-[#E8D8C8] bg-white/85 p-5 shadow-sm backdrop-blur-sm">
                <div className="mb-4 flex items-center gap-2">
                  <ChartIcon className="h-4 w-4 text-[#8A5A32]" />
                  <h2 className="text-base font-semibold text-[#231710]">Quick Insights</h2>
                </div>

                <div className="grid gap-3 sm:grid-cols-5">
                  {[
                    { value: documents.length || 24, label: "Policies Processed", accent: "bg-[#F5E7D6] text-[#8A5A32]" },
                    { value: queriesCount, label: "Queries Answered", accent: "bg-[#EEF7EE] text-[#2F7A3E]" },
                    { value: "98.5%", label: "Accuracy", accent: "bg-[#EEF7EE] text-[#2F7A3E]" },
                    { value: avgMs < 2000 ? "< 2s" : `${(avgMs / 1000).toFixed(1)}s`, label: "Avg Response", accent: "bg-[#FFF3DC] text-[#A86A1F]" },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="rounded-xl border border-[#EADBC9] bg-[#FCF8F3] p-3"
                    >
                      <span className={`inline-block rounded-md px-1.5 py-0.5 text-[10px] font-bold ${stat.accent}`}>
                        ●
                      </span>
                      <div className="mt-2 text-xl font-bold text-[#231710]">{stat.value}</div>
                      <div className="text-[11px] text-[#7D6652]">{stat.label}</div>
                    </div>
                  ))}

                  {/* Mini Sparkline Chart */}
                  <div className="flex items-end rounded-xl border border-[#EADBC9] bg-[#FCF8F3] p-3">
                    <svg viewBox="0 0 120 50" className="h-14 w-full overflow-visible">
                      <defs>
                        <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#C9955B" stopOpacity="0.35" />
                          <stop offset="100%" stopColor="#C9955B" stopOpacity="0" />
                        </linearGradient>
                      </defs>
                      <path
                        d="M4 42 L24 36 L44 38 L64 26 L84 22 L104 12 L116 6 L116 48 L4 48 Z"
                        fill="url(#sparkFill)"
                      />
                      <path
                        d="M4 42 L24 36 L44 38 L64 26 L84 22 L104 12 L116 6"
                        fill="none"
                        stroke="#8A5A32"
                        strokeWidth="2"
                        strokeLinecap="round"
                      />
                      {[
                        [4, 42],
                        [24, 36],
                        [44, 38],
                        [64, 26],
                        [84, 22],
                        [104, 12],
                        [116, 6],
                      ].map(([cx, cy], i) => (
                        <circle key={i} cx={cx} cy={cy} r="2.5" fill="#5C3A21" />
                      ))}
                    </svg>
                  </div>
                </div>
              </section>
            </div>

            {/* Right Column: Ask AgentInsure */}
            <div className="xl:col-span-4">
              <AskPanel
                messages={messages}
                question={question}
                setQuestion={setQuestion}
                onAsk={askAgentInsure}
                busy={busy}
                onVoiceTranscript={(spoken) => askAgentInsure(null, spoken)}
              />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

const rootElement = document.getElementById("root");
if (rootElement) {
  createRoot(rootElement).render(<App />);
}
