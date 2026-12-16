"use client";

import Link from "next/link";
import { Bot, MessageSquare, AlertTriangle, Wrench } from "lucide-react";
import { Card } from "@/components/ui/card";

const AGENTS = [
  {
    type: "riva",
    label: "Riva",
    description: "Sales & product questions — powered by your knowledge base.",
    icon: MessageSquare,
  },
  {
    type: "recovery",
    label: "Recovery",
    description: "Dues policy, payment terms, and follow-up procedures.",
    icon: AlertTriangle,
  },
  {
    type: "service",
    label: "Service",
    description: "Workshop procedures, parts availability, and job status.",
    icon: Wrench,
  },
];

export default function AgentsPage() {
  return (
    <div className="mx-auto max-w-2xl space-y-6 p-6">
      <div className="flex items-center gap-3">
        <Bot className="h-6 w-6 text-primary" />
        <h1 className="text-xl font-semibold">Agents</h1>
      </div>
      <p className="text-sm text-muted-foreground">
        Chat with an agent to get answers from your knowledge base.
      </p>
      <div className="grid gap-4">
        {AGENTS.map((a) => (
          <Link key={a.type} href={`/agents/${a.type}`}>
            <Card className="flex items-center gap-4 p-4 transition-colors hover:bg-muted/50">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                <a.icon className="h-5 w-5 text-primary" />
              </div>
              <div>
                <p className="font-medium">{a.label}</p>
                <p className="text-sm text-muted-foreground">{a.description}</p>
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
