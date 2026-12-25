import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileText, Plus, Save, Trash2, Upload } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Select } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import type { CandidateProfile } from "@/types";

const EMPTY_PROFILE: CandidateProfile = {
  full_name: "",
  professional_title: "",
  years_experience: 0,
  technical_skills: [],
  employment_history: [],
  previous_projects: [],
  certifications: [],
  github_url: "",
  portfolio_url: "",
  linkedin_info: "",
  career_objectives: "",
  strengths: "",
  weaknesses: "",
  preferred_language: "en",
  preferred_answer_length: "short",
  custom_instructions: "",
  resume_filename: "",
  raw_resume_text: "",
};

export function InterviewProfilePage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const fileRef = useRef<HTMLInputElement | null>(null);

  const { data } = useQuery({
    queryKey: ["interview-profile"],
    queryFn: api.getInterviewProfile,
  });

  const [profile, setProfile] = useState<CandidateProfile>(EMPTY_PROFILE);
  const [skillsText, setSkillsText] = useState("");
  const [certsText, setCertsText] = useState("");
  const [parseWarnings, setParseWarnings] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (data) {
      setProfile(data);
      setSkillsText(data.technical_skills.join(", "));
      setCertsText(data.certifications.join(", "));
    }
  }, [data]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.saveInterviewProfile({
        ...profile,
        technical_skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
        certifications: certsText.split(",").map((s) => s.trim()).filter(Boolean),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["interview-profile"] });
      notify("success", "Candidate profile saved — answers will stay grounded in these facts.");
    },
    onError: (e) => notify("error", e instanceof Error ? e.message : String(e)),
  });

  const handleResumeUpload = async (file: File) => {
    setUploading(true);
    setParseWarnings([]);
    try {
      const draft = await api.uploadResume(file);
      setProfile(draft.suggested_profile);
      setSkillsText(draft.suggested_profile.technical_skills.join(", "));
      setCertsText(draft.suggested_profile.certifications.join(", "));
      setParseWarnings(draft.warnings);
      notify("info", `Parsed ${draft.filename} via ${draft.parser_method}. Review carefully before saving.`);
    } catch (e) {
      notify("error", e instanceof Error ? e.message : String(e));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Candidate Interview Profile"
        description="Your verified experience is the ONLY source used for personalized answers. Never invent credentials."
        actions={
          <div className="flex gap-2">
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleResumeUpload(file);
              }}
            />
            <Button variant="secondary" disabled={uploading} onClick={() => fileRef.current?.click()}>
              <Upload className="h-4 w-4" />
              {uploading ? "Parsing..." : "Upload Resume (PDF/DOCX/TXT)"}
            </Button>
            <Button onClick={() => saveMut.mutate()} disabled={saveMut.isPending}>
              <Save className="h-4 w-4" />
              Save Profile
            </Button>
          </div>
        }
      />

      {parseWarnings.length > 0 && (
        <Card className="border-amber-500/40 bg-amber-500/5 space-y-1">
          <div className="text-xs font-semibold text-amber-500 flex items-center gap-1.5">
            <FileText className="h-3.5 w-3.5" />
            Resume Review Notice
          </div>
          {parseWarnings.map((w, i) => (
            <p key={i} className="text-xs text-muted">{w}</p>
          ))}
        </Card>
      )}

      <Card className="grid gap-4 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Full Name</label>
          <Input value={profile.full_name} onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Professional Title</label>
          <Input
            value={profile.professional_title}
            onChange={(e) => setProfile({ ...profile, professional_title: e.target.value })}
            placeholder="Senior Python / FastAPI Developer"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Years of Experience</label>
          <Input
            type="number"
            step="0.5"
            min="0"
            value={profile.years_experience}
            onChange={(e) => setProfile({ ...profile, years_experience: Number(e.target.value) })}
          />
        </div>
        <div className="md:col-span-2">
          <label className="mb-1 block text-xs font-medium text-muted">Technical Skills (comma separated)</label>
          <Input
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
            placeholder="Python, Django, FastAPI, PostgreSQL, Redis, Docker, AWS, React"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Preferred Answer Length</label>
          <Select
            value={profile.preferred_answer_length}
            onChange={(e) =>
              setProfile({
                ...profile,
                preferred_answer_length: e.target.value as CandidateProfile["preferred_answer_length"],
              })
            }
          >
            <option value="short">Short (1–2 sentences)</option>
            <option value="medium">Medium (3–5 sentences)</option>
            <option value="detailed">Detailed (6–10 sentences)</option>
          </Select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">GitHub URL</label>
          <Input value={profile.github_url} onChange={(e) => setProfile({ ...profile, github_url: e.target.value })} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Portfolio URL</label>
          <Input value={profile.portfolio_url} onChange={(e) => setProfile({ ...profile, portfolio_url: e.target.value })} />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Certifications (comma separated)</label>
          <Input value={certsText} onChange={(e) => setCertsText(e.target.value)} />
        </div>
      </Card>

      {/* Employment History */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-fg">Employment History</h3>
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              setProfile({
                ...profile,
                employment_history: [
                  ...profile.employment_history,
                  { company: "", role: "", duration: "", highlights: "" },
                ],
              })
            }
          >
            <Plus className="h-3.5 w-3.5" />
            Add Role
          </Button>
        </div>
        {profile.employment_history.map((item, idx) => (
          <div key={idx} className="grid gap-2 rounded-xl border border-border p-3 md:grid-cols-4 items-center">
            <Input
              placeholder="Company"
              value={item.company}
              onChange={(e) => {
                const next = [...profile.employment_history];
                next[idx] = { ...item, company: e.target.value };
                setProfile({ ...profile, employment_history: next });
              }}
            />
            <Input
              placeholder="Role"
              value={item.role}
              onChange={(e) => {
                const next = [...profile.employment_history];
                next[idx] = { ...item, role: e.target.value };
                setProfile({ ...profile, employment_history: next });
              }}
            />
            <Input
              placeholder="Duration (e.g. 2022–2025)"
              value={item.duration}
              onChange={(e) => {
                const next = [...profile.employment_history];
                next[idx] = { ...item, duration: e.target.value };
                setProfile({ ...profile, employment_history: next });
              }}
            />
            <div className="flex gap-2">
              <Input
                placeholder="Key highlights"
                value={item.highlights}
                onChange={(e) => {
                  const next = [...profile.employment_history];
                  next[idx] = { ...item, highlights: e.target.value };
                  setProfile({ ...profile, employment_history: next });
                }}
              />
              <Button
                variant="ghost"
                size="icon"
                onClick={() =>
                  setProfile({
                    ...profile,
                    employment_history: profile.employment_history.filter((_, i) => i !== idx),
                  })
                }
              >
                <Trash2 className="h-4 w-4 text-rose-500" />
              </Button>
            </div>
          </div>
        ))}
      </Card>

      {/* Previous Projects */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-fg">Previous Projects</h3>
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              setProfile({
                ...profile,
                previous_projects: [
                  ...profile.previous_projects,
                  { name: "", stack: "", role: "", description: "" },
                ],
              })
            }
          >
            <Plus className="h-3.5 w-3.5" />
            Add Project
          </Button>
        </div>
        {profile.previous_projects.map((item, idx) => (
          <div key={idx} className="grid gap-2 rounded-xl border border-border p-3 md:grid-cols-4 items-center">
            <Input
              placeholder="Project Name"
              value={item.name}
              onChange={(e) => {
                const next = [...profile.previous_projects];
                next[idx] = { ...item, name: e.target.value };
                setProfile({ ...profile, previous_projects: next });
              }}
            />
            <Input
              placeholder="Tech Stack"
              value={item.stack}
              onChange={(e) => {
                const next = [...profile.previous_projects];
                next[idx] = { ...item, stack: e.target.value };
                setProfile({ ...profile, previous_projects: next });
              }}
            />
            <Input
              placeholder="Your Role"
              value={item.role}
              onChange={(e) => {
                const next = [...profile.previous_projects];
                next[idx] = { ...item, role: e.target.value };
                setProfile({ ...profile, previous_projects: next });
              }}
            />
            <div className="flex gap-2">
              <Input
                placeholder="Brief outcome / description"
                value={item.description}
                onChange={(e) => {
                  const next = [...profile.previous_projects];
                  next[idx] = { ...item, description: e.target.value };
                  setProfile({ ...profile, previous_projects: next });
                }}
              />
              <Button
                variant="ghost"
                size="icon"
                onClick={() =>
                  setProfile({
                    ...profile,
                    previous_projects: profile.previous_projects.filter((_, i) => i !== idx),
                  })
                }
              >
                <Trash2 className="h-4 w-4 text-rose-500" />
              </Button>
            </div>
          </div>
        ))}
      </Card>

      <Card className="grid gap-4 md:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Strengths</label>
          <textarea
            rows={2}
            value={profile.strengths}
            onChange={(e) => setProfile({ ...profile, strengths: e.target.value })}
            className="w-full rounded-xl border border-border bg-bg p-3 text-xs text-fg"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Areas You Are Improving</label>
          <textarea
            rows={2}
            value={profile.weaknesses}
            onChange={(e) => setProfile({ ...profile, weaknesses: e.target.value })}
            className="w-full rounded-xl border border-border bg-bg p-3 text-xs text-fg"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Career Objectives</label>
          <textarea
            rows={2}
            value={profile.career_objectives}
            onChange={(e) => setProfile({ ...profile, career_objectives: e.target.value })}
            className="w-full rounded-xl border border-border bg-bg p-3 text-xs text-fg"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-muted">Custom Coaching Instructions</label>
          <textarea
            rows={2}
            value={profile.custom_instructions}
            onChange={(e) => setProfile({ ...profile, custom_instructions: e.target.value })}
            placeholder="e.g., Prefer simple vocabulary, emphasize REST API reliability..."
            className="w-full rounded-xl border border-border bg-bg p-3 text-xs text-fg"
          />
        </div>
      </Card>

      {profile.resume_filename && (
        <div className="flex items-center gap-2 text-xs text-muted">
          <Badge tone="emerald">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Last loaded resume: {profile.resume_filename}
          </Badge>
        </div>
      )}
    </div>
  );
}
