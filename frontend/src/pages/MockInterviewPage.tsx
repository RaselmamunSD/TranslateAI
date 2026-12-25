import { useState } from "react";
import { Award, MessageSquare, Play, Send, Sparkles } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

interface MockRound {
  question: string;
  question_bengali: string;
  answer: string;
  score?: number;
  grammar_feedback?: string;
  technical_accuracy?: string;
  better_answer_english?: string;
  feedback_bengali?: string;
  follow_up_question?: string;
}

export function MockInterviewPage() {
  const { notify } = useAppStore();
  const [interviewType, setInterviewType] = useState("backend");
  const [targetRole, setTargetRole] = useState("Backend Developer (Python / FastAPI)");
  const [difficulty, setDifficulty] = useState<"junior" | "intermediate" | "senior">("intermediate");
  const [jobDescription, setJobDescription] = useState("");
  const [rounds, setRounds] = useState<MockRound[]>([]);
  const [currentQ, setCurrentQ] = useState<{ question: string; question_bengali: string } | null>(null);
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState<{
    overall_score: number;
    summary: string;
    summary_bengali: string;
    strengths: string[];
    areas_to_improve: string[];
    recommended_next_steps: string[];
  } | null>(null);

  const askNext = async () => {
    setLoading(true);
    try {
      const res = await api.mockNextQuestion({
        interview_type: interviewType,
        target_role: targetRole,
        job_description: jobDescription,
        previous_questions: rounds.map((r) => r.question),
        difficulty,
      });
      setCurrentQ({ question: res.question, question_bengali: res.question_bengali });
      setAnswer("");
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const evaluate = async () => {
    if (!currentQ || !answer.trim()) return;
    setLoading(true);
    try {
      const ev = await api.mockEvaluate({
        question: currentQ.question,
        candidate_answer: answer.trim(),
        interview_type: interviewType,
        target_role: targetRole,
      });
      setRounds((prev) => [
        ...prev,
        {
          question: currentQ.question,
          question_bengali: currentQ.question_bengali,
          answer: answer.trim(),
          ...ev,
        },
      ]);
      setCurrentQ(null);
      setAnswer("");
      notify("success", `Scored ${ev.score}/10 — review your Bengali & English feedback.`);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  const generateSummary = async () => {
    if (rounds.length === 0) return;
    setLoading(true);
    try {
      const res = await api.mockSummary({
        interview_type: interviewType,
        target_role: targetRole,
        qa_pairs: rounds.map((r) => ({ question: r.question, answer: r.answer })),
      });
      setSummary(res);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Mock Interview Practice"
        description="Unassisted practice mode: AI asks realistic questions, evaluates grammar & technical accuracy, and gives Bengali coaching."
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" disabled={rounds.length === 0 || loading} onClick={generateSummary}>
              <Award className="h-4 w-4" />
              Performance Summary
            </Button>
            <Button disabled={loading} onClick={askNext}>
              <Play className="h-4 w-4" />
              {rounds.length === 0 ? "Start Practice Question" : "Next Question"}
            </Button>
          </div>
        }
      />

      <Card className="grid gap-3 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Category</label>
          <Select value={interviewType} onChange={(e) => setInterviewType(e.target.value)}>
            <option value="backend">Backend Developer</option>
            <option value="python">Python</option>
            <option value="django">Django</option>
            <option value="fastapi">FastAPI</option>
            <option value="devops">DevOps</option>
            <option value="aws">AWS</option>
            <option value="system_design">System Design</option>
            <option value="behavioral">Behavioral</option>
            <option value="hr">HR Interview</option>
            <option value="freelance_discovery">Freelance Discovery</option>
          </Select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Target Role</label>
          <Input value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Difficulty</label>
          <Select value={difficulty} onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}>
            <option value="junior">Junior</option>
            <option value="intermediate">Intermediate</option>
            <option value="senior">Senior</option>
          </Select>
        </div>
        <div className="md:col-span-3">
          <Input
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder="Optional: paste a short job description for tailored mock questions..."
          />
        </div>
      </Card>

      {currentQ && (
        <Card className="border-emerald-500/35 bg-emerald-500/5 space-y-4">
          <div className="space-y-1">
            <Badge tone="emerald">
              <MessageSquare className="h-3.5 w-3.5" />
              Interviewer Question
            </Badge>
            <p className="text-lg font-medium text-fg pt-1">{currentQ.question}</p>
            {currentQ.question_bengali && (
              <p className="text-sm text-sky-400">{currentQ.question_bengali}</p>
            )}
          </div>
          <textarea
            rows={4}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="Type your English answer here (practice answering naturally without looking at hints)..."
            className="w-full rounded-xl border border-border bg-bg p-3.5 text-sm text-fg focus:border-emerald-500 focus:outline-none"
          />
          <Button disabled={loading || !answer.trim()} onClick={evaluate}>
            <Send className="h-4 w-4" />
            Submit Answer for Evaluation
          </Button>
        </Card>
      )}

      {summary && (
        <Card className="border-emerald-500/40 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-base font-semibold text-fg">
              <Sparkles className="h-4 w-4 text-emerald-500" />
              Mock Interview Performance Summary
            </div>
            <Badge tone="emerald">Score: {summary.overall_score}/10</Badge>
          </div>
          <p className="text-sm text-fg">{summary.summary}</p>
          {summary.summary_bengali && (
            <p className="text-sm text-sky-400">{summary.summary_bengali}</p>
          )}
          <div className="grid gap-3 md:grid-cols-3 text-xs">
            <div className="rounded-xl bg-surface-elevated p-3">
              <div className="font-semibold text-emerald-500 mb-1">Strengths</div>
              <ul className="list-disc pl-4 space-y-1 text-fg">
                {summary.strengths.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div className="rounded-xl bg-surface-elevated p-3">
              <div className="font-semibold text-amber-500 mb-1">Areas to Improve</div>
              <ul className="list-disc pl-4 space-y-1 text-fg">
                {summary.areas_to_improve.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div className="rounded-xl bg-surface-elevated p-3">
              <div className="font-semibold text-sky-500 mb-1">Next Steps</div>
              <ul className="list-disc pl-4 space-y-1 text-fg">
                {summary.recommended_next_steps.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
          </div>
        </Card>
      )}

      {rounds.length > 0 && (
        <div className="space-y-4">
          {rounds.map((r, idx) => (
            <Card key={idx} className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-fg">Round {idx + 1}: {r.question}</span>
                <Badge tone={(r.score ?? 0) >= 7 ? "emerald" : "amber"}>{r.score}/10</Badge>
              </div>
              <div className="text-xs text-muted">
                <strong>Your answer:</strong> {r.answer}
              </div>
              <div className="grid gap-3 md:grid-cols-2 text-xs">
                <div className="rounded-xl border border-border bg-surface-elevated/50 p-3 space-y-1">
                  <div className="font-semibold text-fg">Grammar & Clarity</div>
                  <p className="text-muted">{r.grammar_feedback}</p>
                </div>
                <div className="rounded-xl border border-border bg-surface-elevated/50 p-3 space-y-1">
                  <div className="font-semibold text-fg">Technical Accuracy</div>
                  <p className="text-muted">{r.technical_accuracy}</p>
                </div>
                <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-3 space-y-1">
                  <div className="font-semibold text-emerald-500">Improved English Answer</div>
                  <p className="text-fg">{r.better_answer_english}</p>
                </div>
                <div className="rounded-xl border border-sky-500/25 bg-sky-500/5 p-3 space-y-1">
                  <div className="font-semibold text-sky-500">বাংলা ফিডব্যাক</div>
                  <p className="text-fg">{r.feedback_bengali}</p>
                </div>
              </div>
              {r.follow_up_question && (
                <div className="flex items-center justify-between text-xs pt-1">
                  <span className="text-muted">Suggested follow-up: {r.follow_up_question}</span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setCurrentQ({ question: r.follow_up_question!, question_bengali: "" });
                      setAnswer("");
                    }}
                  >
                    Practice Follow-Up
                  </Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
