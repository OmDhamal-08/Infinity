import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";

interface PlaceholderPageProps {
  title: string;
  phase: string;
  description: string;
  deliverables: string[];
}

export function PlaceholderPage({
  title,
  phase,
  description,
  deliverables,
}: PlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">{title}</h1>
        <Badge tone="accent">{phase}</Badge>
      </div>
      <p className="text-sm text-[var(--text-secondary)]">{description}</p>

      <Card>
        <CardContent className="space-y-2.5">
          <div className="text-xs font-medium text-[var(--text-secondary)]">
            Scheduled deliverables
          </div>
          <ul className="list-disc space-y-1 pl-5 text-sm text-[var(--text-secondary)]">
            {deliverables.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
