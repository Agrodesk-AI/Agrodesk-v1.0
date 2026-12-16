"use client";

import { useParams } from "next/navigation";
import { Bot, ArrowLeft } from "lucide-react";
import Link from "next/link";
import { ChatBox } from "@/components/chat-box";

const AGENTS: Record<string, { label: string; description: string }> = {
  riva: { label: "Riva", description: "Sales & product assistant" },
  recovery: { label: "Recovery", description: "Dues & payment follow-up assistant" },
  service: { label: "Service", description: "Workshop & parts assistant" },
};

export default function AgentChatPage() {
  const { type } = useParams<{ type: string }>();
  const agent = AGENTS[type];

  if (!agent) {
    return (
      <div className="flex h-full items-center justify-center">
        <p className="text-muted-foreground">Unknown agent type.</p>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b px-4 py-3">
        <Link href="/agents" className="text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary/10">
          <Bot className="h-5 w-5 text-primary" />
        </div>
        <div>
          <h1 className="text-base font-semibold">{agent.label}</h1>
          <p className="text-xs text-muted-foreground">{agent.description}</p>
        </div>
      </header>
      <ChatBox agentType={type} />
    </div>
  );
}
