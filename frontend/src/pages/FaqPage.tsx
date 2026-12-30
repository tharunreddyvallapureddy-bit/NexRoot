import React, { useState } from 'react';
import { ChevronDown, ChevronRight, HelpCircle } from 'lucide-react';

interface FaqItem {
  category: string;
  question: string;
  answer: string;
}

const FAQ_ITEMS: FaqItem[] = [
  {
    category: 'About Website',
    question: 'What is NexRoot and how is it different from traditional monitoring?',
    answer:
      'NexRoot is an AI-assisted observability and dependency-aware root-cause graph engine for distributed microservices. Unlike traditional threshold-based tools that alert on every slow service, NexRoot analyzes OpenTelemetry-compatible traces, separates local processing time from downstream waiting time, builds a directed NetworkX dependency graph, compares metrics against historical baselines, and ranks the Top 3 suspected root causes with an evidence-based investigation summary.',
  },
  {
    category: 'About Website',
    question: 'How does NexRoot separate real telemetry from simulated telemetry?',
    answer:
      'Every trace, span, metric, and incident carries a telemetry_source tag (real, synthetic, fault_injection, or replay). Synthetic and simulation data never mix unlabelled into production telemetry, and Fault Injection ground truth is stored separately so the root-cause engine never cheats.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use the Overview page?',
    answer:
      'Overview shows total, healthy, degraded, and critical service counts, active incidents, average response time, latency/error trends, and the Service Health & Latency Split table. Use "Seed Synthetic Baseline" to populate demo data and "Run Root-Cause Analysis" to inspect current anomalies.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use Service Topology?',
    answer:
      'Service Topology renders the live NetworkX directed dependency graph using React Flow. Suspected root-cause services are highlighted with red borders, and affected caller paths are animated. Click any node to open a side panel with detailed response/local/waiting metrics, upstream callers, and downstream dependencies.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use Root Cause Analysis & Interactive Incident Replay?',
    answer:
      'Root Cause Analysis displays the incident overview, Top 3 Suspected Root Causes with 5 evidence signal bars, and the dynamically generated AI-Powered Root Cause Investigation Summary. You can also run Scenario A (Database Bottleneck), Scenario B (Payment Bottleneck), or custom service latencies in the Interactive Incident Replay panel.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use Error Timeline, Trace Explorer, and Metrics & Monitoring?',
    answer:
      'Error Timeline orders anomaly events chronologically and highlights the earliest detected event. Trace Explorer lets you filter traces and inspect span waterfalls with local vs. waiting time bars and incomplete-trace warnings. Metrics & Monitoring displays historical baselines (mean, std dev, median, P95, P99) alongside real-time trends without fabricating unavailable CPU/memory data.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use the Fault Injection Lab & Incident History?',
    answer:
      'In Fault Injection Lab, select a target microservice, fault type (High Latency, Database Bottleneck, CPU Spike, Error Injection, Dependency Failure, Memory Pressure), and intensity, then click Inject Fault. NexRoot runs blind detection and verifies whether the engine independently identified your injected target. Incident History lists all past and active incidents—click any row to open its full investigation.',
  },
  {
    category: 'Usage of Each Part',
    question: 'How do I use Settings and Help (AI ChatBot)?',
    answer:
      'Settings shows the active root-cause scoring weights and live FastAPI/SQLite health status. Help (AI ChatBot) lets you ask natural-language questions about live system health, active incidents, scoring formulas, and platform workflows.',
  },
  {
    category: 'Engine & Scoring',
    question: 'How are Local Processing Time and Waiting Time calculated?',
    answer:
      'Local Processing Time = Parent Span Duration - Union of Relevant Child Span Intervals. Overlapping concurrent child spans are merged using interval union so waiting time is never double-counted, and asynchronous fire-and-forget spans do not inflate synchronous waiting time.',
  },
  {
    category: 'Engine & Scoring',
    question: 'Why are Root-Cause Ranking Scores shown as points instead of percentages?',
    answer:
      'NexRoot combines 5 normalized evidence signals (Local Processing Anomaly 0.30, Temporal Precedence 0.25, Dependency Evidence 0.20, Waiting-Time Propagation 0.15, Error Correlation 0.10) scaled by Trace Completeness. Because these are heuristic evidence weights rather than calibrated probabilities, NexRoot displays them as ranking points and marks weak/incomplete cases as Inconclusive.',
  },
];

export const FaqPage: React.FC = () => {
  const [openIdx, setOpenIdx] = useState<number | null>(0);
  const [category, setCategory] = useState<string>('All');

  const categories = ['All', 'About Website', 'Usage of Each Part', 'Engine & Scoring'];
  const visible = FAQ_ITEMS.filter((item) => category === 'All' || item.category === category);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <HelpCircle className="h-6 w-6 text-blue-400" />
            F&amp;Q — About NexRoot &amp; Usage Guide
          </h1>
          <p className="text-sm text-slate-400">
            Everything about the NexRoot platform, how each page works, and how root-cause scoring operates
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                category === cat
                  ? 'bg-blue-600 text-white'
                  : 'border border-slate-700 bg-[#172033] text-slate-300 hover:bg-slate-800'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-3">
        {visible.map((item, idx) => {
          const isOpen = openIdx === idx;
          return (
            <div
              key={item.question}
              className="rounded-xl border border-slate-800 bg-[#172033] transition"
            >
              <button
                type="button"
                onClick={() => setOpenIdx(isOpen ? null : idx)}
                className="flex w-full items-center justify-between gap-4 p-4 text-left"
              >
                <div>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-blue-400">
                    {item.category}
                  </span>
                  <div className="mt-0.5 text-sm font-semibold text-white">{item.question}</div>
                </div>
                {isOpen ? (
                  <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
                ) : (
                  <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
                )}
              </button>
              {isOpen && (
                <div className="border-t border-slate-800 px-4 py-3 text-sm leading-relaxed text-slate-300">
                  {item.answer}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
