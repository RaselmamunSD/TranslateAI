import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { Badge, Button, Card, Input, SectionHeader, Select, Switch } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export function GlossaryPage() {
  const qc = useQueryClient();
  const { notify } = useAppStore();
  const [term, setTerm] = useState("");
  const [preferred, setPreferred] = useState("");
  const [category, setCategory] = useState("technical");
  const [preserveExact, setPreserveExact] = useState(true);

  const { data: terms = [] } = useQuery({
    queryKey: ["glossary"],
    queryFn: api.listGlossary,
  });

  const createMut = useMutation({
    mutationFn: () =>
      api.createGlossaryTerm({
        term: term.trim(),
        preferred_translation: preferred.trim(),
        category,
        pronunciation_hint: "",
        notes: "",
        preserve_exact: preserveExact,
      }),
    onSuccess: () => {
      setTerm("");
      setPreferred("");
      qc.invalidateQueries({ queryKey: ["glossary"] });
      notify("success", "Term added to glossary.");
    },
    onError: (e) => notify("error", e instanceof Error ? e.message : String(e)),
  });

  const seedMut = useMutation({
    mutationFn: api.seedGlossary,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["glossary"] });
      notify("success", "Default software engineering terms seeded.");
    },
  });

  const deleteMut = useMutation({
    mutationFn: api.deleteGlossaryTerm,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["glossary"] }),
  });

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Vocabulary & Technical Glossary"
        description="Keep Django, FastAPI, AWS, Docker, Kubernetes, PostgreSQL, DevOps, and client-specific terms accurate during live calls."
        actions={
          <Button variant="secondary" onClick={() => seedMut.mutate()}>
            <Sparkles className="h-4 w-4" />
            Load Tech Stack Presets
          </Button>
        }
      />

      <Card className="space-y-4">
        <h2 className="text-sm font-semibold text-fg">Add Custom Term</h2>
        <div className="grid gap-3 md:grid-cols-4">
          <Input value={term} onChange={(e) => setTerm(e.target.value)} placeholder="Term (e.g., Kubernetes)" />
          <Input
            value={preferred}
            onChange={(e) => setPreferred(e.target.value)}
            placeholder="Preferred translation / note"
          />
          <Select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="technical">Technical</option>
            <option value="framework">Framework</option>
            <option value="cloud">Cloud / DevOps</option>
            <option value="business">Business / Pricing</option>
            <option value="client">Client / Product Name</option>
          </Select>
          <Button disabled={!term.trim()} onClick={() => createMut.mutate()}>
            <Plus className="h-4 w-4" />
            Add Term
          </Button>
        </div>
        <Switch
          checked={preserveExact}
          onCheckedChange={setPreserveExact}
          label="Preserve exact spelling/pronunciation in English & Bengali"
        />
      </Card>

      <Card className="overflow-x-auto">
        {terms.length === 0 ? (
          <p className="py-10 text-center text-sm text-muted">
            Your glossary is empty. Click &ldquo;Load Tech Stack Presets&rdquo; or add custom project terms above.
          </p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted">
                <th className="py-2.5 pr-4">Term</th>
                <th className="py-2.5 pr-4">Preferred / Note</th>
                <th className="py-2.5 pr-4">Category</th>
                <th className="py-2.5 pr-4">Mode</th>
                <th className="py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {terms.map((item) => (
                <tr key={item.id} className="border-b border-border/50">
                  <td className="py-2.5 pr-4 font-semibold text-fg">{item.term}</td>
                  <td className="py-2.5 pr-4 text-muted text-xs">{item.preferred_translation || item.notes || "—"}</td>
                  <td className="py-2.5 pr-4"><Badge tone="neutral">{item.category}</Badge></td>
                  <td className="py-2.5 pr-4">
                    <Badge tone={item.preserve_exact ? "emerald" : "blue"}>
                      {item.preserve_exact ? "Keep Exact" : "Custom Map"}
                    </Badge>
                  </td>
                  <td className="py-2.5 text-right">
                    <Button variant="ghost" size="icon" onClick={() => deleteMut.mutate(item.id)}>
                      <Trash2 className="h-4 w-4 text-rose-500" />
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
