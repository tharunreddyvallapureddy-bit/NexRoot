import React, { useState } from 'react';
import { Bot, Send, Sparkles, ThumbsUp, User } from 'lucide-react';
import { nexrootApi } from '../services/api';

interface ChatMessage {
  role: 'assistant' | 'user';
  text: string;
  question?: string;
  suggestions?: string[];
  trainedInfo?: string;
  liked?: boolean;
}

const INITIAL_SUGGESTIONS = [
  'What is my current workspace health and latest incident?',
  'How does local processing vs waiting time work?',
  'How do I connect OpenTelemetry in Production?',
  'How is the root-cause ranking score calculated?',
];

export const HelpPage: React.FC = () => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      text: "Hello! I'm the NexRoot Self-Learning AI Assistant. Ask me any question about your live workspace, microservices, incidents, OpenTelemetry setup, RBAC, or root-cause analysis — I automatically learn from every question asked.",
      suggestions: INITIAL_SUGGESTIONS,
    },
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setSending(true);

    try {
      const res = await nexrootApi.sendHelpChat(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.reply,
          question: trimmed,
          suggestions: res.suggestions,
          trainedInfo: `Model Corpus: ${res.corpus_size} entries (${res.learned_questions} learned)`,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: 'Unable to reach the NexRoot AI endpoint at /api/help/chat.',
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleHelpful = async (idx: number) => {
    const msg = messages[idx];
    if (!msg.question || msg.liked) return;
    await nexrootApi.sendHelpFeedback(msg.question, msg.text);
    setMessages((prev) =>
      prev.map((m, i) => (i === idx ? { ...m, liked: true } : m))
    );
  };

  return (
    <div className="flex h-[calc(100vh-7rem)] flex-col gap-4">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Sparkles className="h-6 w-6 text-blue-400" />
          Help — Self-Learning AI ChatBot
        </h1>
        <p className="text-sm text-slate-400">
          Trained on NexRoot research + live workspace telemetry; automatically learns as users ask more questions
        </p>
      </div>

      <div className="flex flex-1 flex-col overflow-hidden rounded-xl border border-slate-800 bg-[#172033]">
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex items-start gap-3 ${m.role === 'user' ? 'justify-end' : ''}`}
            >
              {m.role === 'assistant' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-600/20 text-blue-400 ring-1 ring-blue-500/30">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-2xl rounded-xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'border border-slate-800 bg-[#0B1120] text-slate-200'
                }`}
              >
                <div className="whitespace-pre-wrap">{m.text}</div>
                {m.trainedInfo && (
                  <div className="mt-2 flex items-center justify-between border-t border-slate-800 pt-2 text-[11px] text-slate-400">
                    <span>{m.trainedInfo}</span>
                    {m.question && (
                      <button
                        type="button"
                        onClick={() => handleHelpful(idx)}
                        className={`flex items-center gap-1 rounded px-2 py-0.5 ${
                          m.liked ? 'text-emerald-400' : 'hover:text-blue-400'
                        }`}
                      >
                        <ThumbsUp className="h-3 w-3" />
                        {m.liked ? 'Reinforced' : 'Helpful'}
                      </button>
                    )}
                  </div>
                )}
                {m.suggestions && m.suggestions.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-800 pt-2.5">
                    {m.suggestions.map((s) => (
                      <button
                        key={s}
                        type="button"
                        onClick={() => sendMessage(s)}
                        className="rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-xs text-blue-300 transition hover:bg-blue-500/20"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {m.role === 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-700 text-slate-200">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}
          {sending && (
            <div className="text-xs text-slate-400">NexRoot AI is analyzing and updating its model...</div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="flex items-center gap-3 border-t border-slate-800 bg-[#111827] p-4"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask any question about NexRoot, your services, or incidents..."
            className="flex-1 rounded-lg border border-slate-700 bg-[#0B1120] px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </form>
      </div>
    </div>
  );
};
