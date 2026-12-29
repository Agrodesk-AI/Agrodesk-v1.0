"use client";

import Image from "next/image";
import { ScrollFade, useScrollFade } from "@/components/foundations/scroll-fade/scroll-fade";

import { Mic, MicOff, Send } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, apiJson } from "@/lib/api";
import {
  FARMER_CHAT_CONSENT_PATH,
  FARMER_CHAT_PATH,
  type FarmerChatConsentRequest,
  type FarmerChatConsentResponse,
  type FarmerChatInterest,
  type FarmerChatRequest,
  type FarmerChatResponse,
  type FarmerChatTurn,
} from "@/lib/generated/farmer-chat";
import { cn } from "@/lib/utils";

interface BrowserRecognition {
  lang: string;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type RecognitionWindow = Window & {
  SpeechRecognition?: new () => BrowserRecognition;
  webkitSpeechRecognition?: new () => BrowserRecognition;
};

type ChatMessage = FarmerChatTurn & Pick<FarmerChatResponse, "audio_url" | "sources">;

function recognitionClass() {
  const browser = window as RecognitionWindow;
  return browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
}

export default function ChatPage() {
  const t = useTranslations("farm");
  const buy = useTranslations("buy");
  const locale = useLocale();
  const [farmerLanguage, setFarmerLanguage] = useState<string>();
  const language = farmerLanguage ?? locale;
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [offer, setOffer] = useState<FarmerChatInterest>();
  const [sharing, setSharing] = useState(false);
  const [routingResult, setRoutingResult] = useState<FarmerChatConsentResponse>();
  const [voiceEntry, setVoiceEntry] = useState(false);
  const [hasMic, setHasMic] = useState(false);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<"chatSendError" | "chatOffline" | "chatMicError" | "chatConsentError" | "chatConsentChanged">();
  const fade = useScrollFade();
  const log = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const recognition = useRef<BrowserRecognition>(null);
  const sending = useRef(false);

  useEffect(() => {
    setVoiceEntry(window.location.hash === "#talk");
    setHasMic(Boolean(recognitionClass()));
    let active = true;
    apiJson.get<{ language: string }>("/v1/farmer/me")
      .then(({ language }) => { if (active) setFarmerLanguage(language); })
      .catch(() => {});
    return () => {
      active = false;
      if (recognition.current) {
        recognition.current.onerror = null;
        recognition.current.onend = null;
        recognition.current.onresult = null;
        recognition.current.abort();
      }
    };
  }, []);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, pending]);

  function toggleMic() {
    if (recognition.current) {
      recognition.current.stop();
      return;
    }
    const Recognition = recognitionClass();
    if (!Recognition) return;
    const instance = new Recognition();
    instance.lang = language === "en" ? "en-IN" : language;
    instance.onresult = (event) => {
      const spoken = event.results[0]?.[0]?.transcript;
      if (spoken) setDraft((value) => (value.trim() ? value.trimEnd() + " " + spoken : spoken).slice(0, 1000));
    };
    instance.onerror = () => setError("chatMicError");
    instance.onend = () => {
      recognition.current = null;
      setListening(false);
      composer.current?.focus();
    };
    try {
      instance.start();
      setVoiceEntry(false);
      recognition.current = instance;
      setListening(true);
      setError(undefined);
    } catch {
      setError("chatMicError");
    }
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || sending.current || listening) return;
    const history = messages.slice(-8).map(({ role, text }) => ({ role, text }));
    const request: FarmerChatRequest = { message, language, history };
    const thread: ChatMessage[] = [...messages, { role: "user", text: message }];
    sending.current = true;
    setMessages(thread);
    setError(undefined);
    setDraft("");
    setPending(true);
    try {
      const answer = await apiJson.post<FarmerChatResponse>(FARMER_CHAT_PATH, request);
      if (answer.buying_interest) {
        setOffer(answer.buying_interest);
        setRoutingResult(undefined);
      }
      setMessages([...thread, {
        role: "assistant", text: answer.reply, sources: answer.sources, audio_url: answer.audio_url,
      }]);
    } catch {
      setMessages(messages);
      setDraft(message);
      setError(navigator.onLine ? "chatSendError" : "chatOffline");
    } finally {
      sending.current = false;
      setPending(false);
    }
  }

  async function shareInterest() {
    if (!offer || sharing) return;
    setSharing(true);
    setError(undefined);
    const url = FARMER_CHAT_CONSENT_PATH.replace("{interest_id}", encodeURIComponent(offer.id));
    const request: FarmerChatConsentRequest = {
      consent_granted: true,
      consent_version: offer.consent_version,
      consent_language: offer.consent_language,
    };
    try {
      const result = await apiJson.post<FarmerChatConsentResponse>(url, request);
      setRoutingResult(result);
      setOffer(undefined);
    } catch (failure) {
      if (failure instanceof ApiError && failure.code === "stale_consent_text") {
        setOffer(undefined);
        setError("chatConsentChanged");
      } else {
        setError("chatConsentError");
      }
    } finally {
      setSharing(false);
    }
  }

  return (
    <section className="space-y-3">
      <header className="flex items-center gap-4 rounded-3xl border border-border-button-default bg-background-primary-default p-4">
        <Image src="/stitch/kisan.webp" alt="" width={64} height={64} className="size-16 shrink-0 rounded-2xl object-contain" />
        <div>
          <h1 className="text-title-2-semibold text-text">{t("kisanMitraTitle")}</h1>
          <p className="mt-1 text-sm text-muted">{t("kisanMitraBody")}</p>
        </div>
      </header>
      <div className="relative overflow-hidden rounded-3xl">
        <ScrollFade progress={fade.progress} />
        <div tabIndex={0} onScroll={fade.onScroll}
          aria-label={t("chatMessages")}
          className="h-[min(49dvh,28rem)] space-y-3 overflow-y-auto rounded-3xl border border-border bg-surface p-3"
          ref={log}
          role="log"
        >
          {messages.length === 0 && <p className="text-sm text-muted">{t("chatHello")}</p>}
          {messages.map((message, index) => (
            <div
              key={index}
              className={cn(
                "w-fit max-w-[92%] rounded-lg px-3 py-2 text-sm",
                message.role === "user" ? "ml-auto bg-primary text-primary-fg" : "bg-bg text-text",
              )}
            >
              <p className="whitespace-pre-wrap break-words">{message.text}</p>
              {!!message.sources?.length && (
                <ul className="mt-2 space-y-1">
                  {message.sources.map((source, sourceIndex) => (
                    <li key={sourceIndex}>
                      <a
                        className="break-words text-primary underline"
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {source.title}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
              {message.audio_url && (
                <audio aria-label={t("chatAudio")} controls preload="none" src={message.audio_url} className="mt-2 w-full" />
              )}
            </div>
          ))}
          {pending && <p className="text-sm text-muted">{t("chatThinking")}</p>}
        </div>
      </div>

      {offer && (
        <section
          aria-labelledby="chat-consent-title"
          className="space-y-2 rounded-lg border border-border bg-surface p-3"
          data-testid="chat-buying-consent"
        >
          <h2 className="font-semibold" id="chat-consent-title">{t("chatShareTitle")}</h2>
          <p className="text-sm text-text">{t("chatShareModel", { model: offer.model })} · {buy(`timeline.${offer.timeline}`)}</p>
          <p className="text-sm text-muted" lang={offer.consent_language}>{offer.consent_text}</p>
          <div className="flex flex-wrap gap-2">
            <Button disabled={sharing} onClick={shareInterest} type="button" size="lg">
              {t(sharing ? "chatSharing" : "chatShareAgree")}
            </Button>
            <Button disabled={sharing} onClick={() => setOffer(undefined)} type="button" size="lg" variant="outline">
              {t("chatShareLater")}
            </Button>
          </div>
        </section>
      )}
      {routingResult && (
        <p className="rounded-lg border border-border bg-surface p-3 text-sm" role="status">
          {routingResult.status === "waitlist"
            ? t("chatWaitlist")
            : routingResult.dealer_name
              ? t("chatSharedWith", { dealer: routingResult.dealer_name })
              : t("chatRequestSaved")}
        </p>
      )}
      <form className="space-y-2" onSubmit={send}>
        {voiceEntry && !error && <p role="status" className="text-body-medium text-text-primary">{t(hasMic ? "voiceHint" : "chatMicError")}</p>}
        <div className="flex items-end gap-2">
          <textarea
            aria-label={t("chatInput")}
            className="min-h-12 min-w-0 flex-1 resize-none rounded-lg border border-border bg-surface px-3 py-2 text-base text-text placeholder:text-muted"
            disabled={pending}
            maxLength={1000}
            onChange={(event) => setDraft(event.target.value)}
            placeholder={t("chatInput")}
            ref={composer}
            rows={2}
            value={draft}
          />
          {hasMic && (
            <Button
              aria-label={t(listening ? "chatStopMic" : "chatMic")}
              aria-pressed={listening}
              className="h-12 w-12 shrink-0 px-0"
              disabled={pending}
              onClick={toggleMic}
              type="button"
              variant="outline"
            >
              {listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
            </Button>
          )}
          <Button
            aria-label={t("chatSend")}
            className="h-12 w-12 shrink-0 px-0"
            disabled={pending || listening || !draft.trim()}
            type="submit"
          >
            <Send className="h-5 w-5" />
          </Button>
        </div>
        {listening && <p className="text-sm text-muted" role="status">{t("chatListening")}</p>}
        {error && <p className="text-sm text-danger" role="alert">{t(error)}</p>}
      </form>
    </section>
  );
}
