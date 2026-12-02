import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState, useRef, useEffect } from "react";
import { Brain, Send, ShieldAlert, Stethoscope, Activity, AlertCircle, Globe, ChevronDown, ArrowRight, Phone } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { aiAPI } from "@/lib/api";
import { toast } from "sonner";

export const Route = createFileRoute("/symptom-check")({
  head: () => ({
    meta: [
      { title: "AI symptom checker — MediConnect" },
      { name: "description", content: "Describe your symptoms and get an AI triage." }
    ],
  }),
  component: SymptomCheck,
});

const commonSymptoms = ["Fever", "Headache", "Chest pain", "Cough", "Shortness of breath", "Dizziness", "Nausea", "Rash"];
const templates = [
  "I have been experiencing [symptom] for the last [duration]. It feels [describe feeling].",
  "My [body part] hurts when I [action]. The pain is sharp/dull.",
  "I have a fever of [temperature] and also feel [other symptoms]."
];
const languages = ["English", "Telugu", "Tamil"];

type Message = { from: "bot" | "user"; text: string };

function SymptomCheck() {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([
    { from: "bot", text: "Hello. I'm your AI triage assistant. Please tell me your symptoms in detail." },
  ]);
  const [input, setInput] = useState("");
  const [severity, setSeverity] = useState(4);
  const [language, setLanguage] = useState("English");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<any>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [messages, isAnalyzing]);

  const send = (text: string) => {
    if (!text.trim() || isAnalyzing) return;
    setMessages((m) => [...m, { from: "user", text }]);
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send(input);
    }
  };

  const analyse = async () => {
    const userMessages = messages.filter((m) => m.from === "user").map((m) => m.text);
    if (userMessages.length === 0) {
      toast.error("Please enter some symptoms first.");
      return;
    }

    setIsAnalyzing(true);
    try {
      const response = await aiAPI.symptomCheck({
        symptoms: userMessages,
        duration: "not specified",
        severity,
        language
      });
      
      const urgencyMap: Record<string, string> = { low: "Low", medium: "Medium", high: "High", emergency: "High" };
      const toneMap: Record<string, string> = { low: "success", medium: "warning", high: "emergency", emergency: "emergency" };
      const urgency = response.urgency || "medium";
      setResult({
        urgency: urgencyMap[urgency] || "Medium",
        tone: toneMap[urgency] || "warning",
        conditions: response.possible_conditions || [],
        specialist: response.suggested_specialty || "General Practice",
      });

      setMessages((m) => [...m, { from: "bot", text: response.disclaimer || "Analysis complete." }]);
      
      if (response.follow_up_questions?.length) {
        setMessages(m => [...m, { from: "bot", text: response.follow_up_questions.join("\n") }]);
      }

    } catch (error: any) {
      toast.error("Failed to analyze symptoms. Please try again.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col h-[85vh] lg:h-[80vh] bg-surface rounded-3xl border border-border overflow-hidden shadow-sm">
        {/* Header */}
        <div className="px-6 py-4 border-b border-border bg-surface-alt/50 backdrop-blur-md flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="bg-primary/15 p-2 rounded-xl text-primary">
              <Brain size={24} strokeWidth={2} />
            </div>
            <div>
              <h1 className="text-lg font-semibold">AI Symptom Checker</h1>
              <p className="text-xs text-muted-foreground">Powered by advanced LLM</p>
            </div>
          </div>
          
          <div className="flex items-center gap-3">
            <div className="relative flex items-center gap-2 bg-surface border border-border rounded-lg px-3 py-1.5 shadow-sm transition-all focus-within:border-primary focus-within:ring-1 focus-within:ring-primary/20">
              <Globe size={14} className="text-muted-foreground" />
              <select 
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="appearance-none bg-transparent text-sm font-medium outline-none text-foreground pr-5 cursor-pointer"
              >
                {languages.map(l => <option key={l} value={l}>{l}</option>)}
              </select>
              <ChevronDown size={14} className="pointer-events-none absolute right-2.5 text-muted-foreground" />
            </div>
            
            <button 
              onClick={analyse}
              disabled={isAnalyzing || messages.filter(m => m.from === "user").length === 0}
              className="bg-primary hover:bg-primary/90 text-primary-foreground text-sm font-medium px-4 py-2 rounded-lg transition-colors flex items-center gap-2 disabled:opacity-50"
            >
              <Activity size={16} /> Analyze
            </button>
          </div>
        </div>

        {/* Main Content Area */}
        <div className="flex-1 flex flex-col lg:flex-row overflow-hidden">
          
          {/* Chat Area */}
          <div className="flex-1 flex flex-col border-r border-border bg-background">
            {/* Messages */}
            <div ref={chatRef} className="flex-1 overflow-y-auto p-6 space-y-6">
              {messages.map((m, i) => (
                <div key={i} className={`flex ${m.from === "user" ? "justify-end" : "justify-start"}`}>
                  <div className={`max-w-[85%] rounded-2xl px-5 py-3 shadow-sm ${
                    m.from === "bot" 
                      ? "bg-surface border border-border text-foreground rounded-tl-sm" 
                      : "bg-primary text-primary-foreground rounded-tr-sm"
                  }`}>
                    {m.text.split('\n').map((line, j) => (
                      <p key={j} className="mb-1 last:mb-0 text-sm leading-relaxed">{line}</p>
                    ))}
                  </div>
                </div>
              ))}
              {isAnalyzing && (
                <div className="flex justify-start">
                  <div className="bg-surface border border-border rounded-2xl rounded-tl-sm px-5 py-4 flex gap-1 items-center">
                    <div className="w-2 h-2 rounded-full bg-primary/40 animate-bounce"></div>
                    <div className="w-2 h-2 rounded-full bg-primary/60 animate-bounce delay-75"></div>
                    <div className="w-2 h-2 rounded-full bg-primary/80 animate-bounce delay-150"></div>
                  </div>
                </div>
              )}
            </div>

            {/* Suggestions & Input */}
            <div className="p-4 bg-surface border-t border-border">
              <div className="flex flex-wrap gap-2 mb-4">
                {commonSymptoms.map(s => (
                  <button 
                    key={s} 
                    onClick={() => send(s)}
                    className="text-xs bg-surface-alt hover:bg-border transition px-3 py-1.5 rounded-full text-foreground border border-border/50"
                  >
                    {s}
                  </button>
                ))}
              </div>
              
              <div className="flex flex-col gap-2 mb-4">
                <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Quick Templates</span>
                <div className="flex flex-col gap-2">
                  {templates.map((t, i) => (
                    <button
                      key={i}
                      onClick={() => setInput(t)}
                      className="text-xs text-left bg-primary/5 hover:bg-primary/10 transition px-3 py-2 rounded-lg text-primary border border-primary/20"
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>
              
              <div className="flex items-end gap-3">
                <div className="flex-1 bg-surface-alt rounded-2xl border border-border p-1 flex items-center transition-all focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/10">
                  <textarea
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Type your symptoms here..."
                    className="flex-1 bg-transparent border-none outline-none resize-none px-4 py-2 text-sm max-h-32 min-h-[44px]"
                    rows={1}
                  />
                  <button 
                    onClick={() => send(input)}
                    disabled={!input.trim()}
                    className="p-2.5 rounded-xl bg-primary text-primary-foreground disabled:opacity-50 transition-colors mx-1"
                  >
                    <Send size={18} />
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Result Panel */}
          <div className="w-full lg:w-[380px] bg-surface flex flex-col">
            <div className="p-6 border-b border-border">
              <h3 className="font-semibold text-foreground flex items-center gap-2">
                <ShieldAlert size={18} className="text-primary" /> Assessment Result
              </h3>
            </div>
            
            <div className="flex-1 overflow-y-auto p-6">
              {!result ? (
                <div className="h-full flex flex-col items-center justify-center text-center opacity-60">
                  <Activity size={48} className="text-muted-foreground mb-4 opacity-50" />
                  <p className="text-sm font-medium">No assessment yet</p>
                  <p className="text-xs text-muted-foreground mt-2 max-w-[200px]">Describe your symptoms and click Analyze to get AI insights.</p>
                </div>
              ) : (
                <div className="space-y-6 animate-in fade-in duration-500">
                  <div className={`p-4 rounded-2xl border ${
                    result.tone === "emergency" ? "bg-emergency/10 border-emergency text-emergency" :
                    result.tone === "warning" ? "bg-warning/10 border-warning text-warning" :
                    "bg-success/10 border-success text-success"
                  }`}>
                    <div className="flex items-center gap-2 font-semibold mb-1">
                      <AlertCircle size={18} /> Urgency: {result.urgency}
                    </div>
                    {result.tone === "emergency" && (
                      <p className="text-xs font-medium mt-2">Seek immediate medical attention.</p>
                    )}
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">Possible Conditions</h4>
                    <div className="space-y-2">
                      {result.conditions.map((c: string, idx: number) => (
                        <div key={idx} className="p-3 bg-surface-alt rounded-xl border border-border/50 text-sm">
                          {c}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3 flex items-center gap-2">
                      <Stethoscope size={14} /> Recommended Action
                    </h4>

                    {result.tone === "emergency" ? (
                      /* Emergency: show ER button + nearest available doctor */
                      <div className="space-y-3">
                        <div className="p-3 rounded-xl border border-emergency/40 bg-emergency/10 text-emergency text-xs font-medium text-center">
                          ⚠️ Your symptoms may require <strong>immediate emergency care</strong>. Do not delay.
                        </div>
                        <button
                          onClick={() => navigate({ to: "/emergency" })}
                          className="w-full p-4 bg-emergency hover:bg-emergency/90 active:scale-[0.98] transition-all rounded-xl text-white font-semibold text-sm text-center flex items-center justify-center gap-2"
                        >
                          <Phone size={16} /> Go to Emergency Services
                        </button>
                        <button
                          onClick={() => navigate({ to: "/doctors" })}
                          className="w-full p-3 bg-surface hover:bg-surface-alt active:scale-[0.98] transition-all rounded-xl border border-border text-foreground font-medium text-sm text-center flex items-center justify-center gap-2 group"
                        >
                          Or browse all doctors
                          <ArrowRight size={14} className="group-hover:translate-x-1 transition-transform" />
                        </button>
                      </div>
                    ) : (
                      /* Normal: navigate to doctors with specialty filter */
                      <>
                        <button
                          onClick={() => navigate({ to: "/doctors", search: { specialty: result.specialist } })}
                          className="w-full p-4 bg-primary/5 hover:bg-primary/15 active:scale-[0.98] transition-all rounded-xl border border-primary/20 text-primary font-medium text-sm text-center flex items-center justify-center gap-2 group"
                        >
                          {result.specialist}
                          <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
                        </button>
                        <p className="text-xs text-muted-foreground text-center mt-2">Tap to find available {result.specialist}s</p>
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>
            
            {/* Severity Slider */}
            <div className="p-6 border-t border-border bg-surface-alt/30">
              <div className="flex justify-between text-xs font-medium text-muted-foreground mb-2">
                <span>Pain Level</span>
                <span className="text-foreground">{severity}/10</span>
              </div>
              <input 
                type="range" min="1" max="10" 
                value={severity} onChange={(e) => setSeverity(parseInt(e.target.value))}
                className="w-full accent-primary h-1.5 bg-border rounded-full appearance-none cursor-pointer"
              />
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
