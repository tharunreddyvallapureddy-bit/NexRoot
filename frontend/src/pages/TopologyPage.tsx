import React, { useEffect, useMemo, useState } from 'react';
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { RefreshCw, X } from 'lucide-react';
import { nexrootApi } from '../services/api';
import { useLiveTelemetryStream } from '../hooks/useLiveTelemetryStream';
import type { TopologyNode, TopologyResponse } from '../types/api';
import { StatusBadge } from '../components/StatusBadge';

const ServiceNodeCard: React.FC<NodeProps> = ({ data }) => {
  const n = data as unknown as TopologyNode;
  const borderClass = n.is_root_cause
    ? 'border-red-500 ring-2 ring-red-500/40 bg-red-950/30'
    : n.is_affected
    ? 'border-amber-500/80 bg-amber-950/20'
    : n.health_status === 'critical'
    ? 'border-red-500/70 bg-[#172033]'
    : n.health_status === 'degraded'
    ? 'border-amber-500/70 bg-[#172033]'
    : 'border-slate-700 bg-[#172033]';

  return (
    <div className={`w-60 rounded-xl border-2 p-3.5 shadow-lg ${borderClass}`}>
      <Handle type="target" position={Position.Left} className="!bg-blue-400" />
      <div className="flex items-center justify-between gap-2">
        <span className="truncate text-sm font-bold text-white">{n.service_name}</span>
        <StatusBadge status={n.is_root_cause ? 'critical' : n.health_status} />
      </div>
      {n.is_root_cause && (
        <div className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-red-400">
          Suspected Root Cause
        </div>
      )}
      {n.is_affected && !n.is_root_cause && (
        <div className="mt-1 text-[11px] font-medium text-amber-400">
          Affected Caller
        </div>
      )}
      <div className="mt-2.5 grid grid-cols-2 gap-1.5 text-xs">
        <div className="rounded bg-[#0B1120]/80 px-2 py-1">
          <div className="text-[10px] text-slate-400">Response</div>
          <div className="font-semibold text-slate-200">{n.response_time_ms.toFixed(1)} ms</div>
        </div>
        <div className="rounded bg-[#0B1120]/80 px-2 py-1">
          <div className="text-[10px] text-slate-400">Local</div>
          <div className="font-semibold text-emerald-400">{n.local_processing_ms.toFixed(1)} ms</div>
        </div>
        <div className="rounded bg-[#0B1120]/80 px-2 py-1">
          <div className="text-[10px] text-slate-400">Waiting</div>
          <div className="font-semibold text-amber-400">{n.waiting_time_ms.toFixed(1)} ms</div>
        </div>
        <div className="rounded bg-[#0B1120]/80 px-2 py-1">
          <div className="text-[10px] text-slate-400">Error Rate</div>
          <div className="font-semibold text-slate-200">{(n.error_rate * 100).toFixed(1)}%</div>
        </div>
      </div>
      <Handle type="source" position={Position.Right} className="!bg-blue-400" />
    </div>
  );
};

const nodeTypes = { serviceNode: ServiceNodeCard };

export const TopologyPage: React.FC<{ searchQuery: string }> = ({ searchQuery }) => {
  const [topology, setTopology] = useState<TopologyResponse | null>(null);
  const [selectedNode, setSelectedNode] = useState<TopologyNode | null>(null);
  const [loading, setLoading] = useState(true);

  const loadTopology = async () => {
    setLoading(true);
    try {
      const data = await nexrootApi.getTopology();
      setTopology(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTopology();
  }, []);

  useLiveTelemetryStream(() => {
    loadTopology();
  });

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!topology) return { flowNodes: [], flowEdges: [] };
    const filtered = topology.nodes.filter((n) =>
      n.service_name.toLowerCase().includes(searchQuery.toLowerCase())
    );
    const visibleIds = new Set(filtered.map((n) => n.id));

    const nodes: Node[] = filtered.map((n) => ({
      id: n.id,
      type: 'serviceNode',
      position: n.position,
      data: n as unknown as Record<string, unknown>,
    }));

    const edges: Edge[] = topology.edges
      .filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target))
      .map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        animated: e.is_affected_path,
        label: `${e.avg_latency_ms.toFixed(0)} ms (${e.call_count})`,
        labelStyle: { fill: '#CBD5E1', fontSize: 11 },
        labelBgStyle: { fill: '#0B1120', fillOpacity: 0.85 },
        style: {
          stroke: e.is_affected_path ? '#EF4444' : '#3B82F6',
          strokeWidth: e.is_affected_path ? 2.5 : 1.5,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: e.is_affected_path ? '#EF4444' : '#3B82F6',
        },
      }));

    return { flowNodes: nodes, flowEdges: edges };
  }, [topology, searchQuery]);

  return (
    <div className="flex h-[calc(100vh-7rem)] flex-col gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Service Dependency Topology</h1>
          <p className="text-sm text-slate-400">
            Directed NetworkX dependency graph — click any service node to inspect metrics and neighbors
          </p>
        </div>
        <button
          type="button"
          onClick={loadTopology}
          className="flex items-center gap-2 rounded-lg border border-slate-700 bg-[#172033] px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Graph
        </button>
      </div>

      <div className="relative flex-1 overflow-hidden rounded-xl border border-slate-800 bg-[#0B1120]">
        {flowNodes.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm text-slate-400">
            No service dependencies discovered yet. Seed synthetic traces or ingest OpenTelemetry spans.
          </div>
        ) : (
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            nodeTypes={nodeTypes}
            fitView
            onNodeClick={(_, node) => setSelectedNode(node.data as unknown as TopologyNode)}
          >
            <Background color="#1E293B" gap={20} />
            <Controls />
            <MiniMap nodeColor={(n) => ((n.data as unknown as TopologyNode)?.is_root_cause ? '#EF4444' : '#3B82F6')} />
          </ReactFlow>
        )}

        {selectedNode && (
          <div className="absolute right-4 top-4 z-10 w-80 rounded-xl border border-slate-700 bg-[#111827]/95 p-5 shadow-2xl backdrop-blur">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">{selectedNode.service_name}</h3>
              <button
                type="button"
                onClick={() => setSelectedNode(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <StatusBadge status={selectedNode.health_status} />
              <span className="text-xs text-slate-400">Anomaly: {selectedNode.anomaly_status}</span>
            </div>

            <div className="mt-4 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-400">Avg Response Time</span>
                <span className="font-semibold text-white">{selectedNode.response_time_ms.toFixed(2)} ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Local Processing Time</span>
                <span className="font-semibold text-emerald-400">{selectedNode.local_processing_ms.toFixed(2)} ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Downstream Waiting Time</span>
                <span className="font-semibold text-amber-400">{selectedNode.waiting_time_ms.toFixed(2)} ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Error Rate</span>
                <span className="font-semibold text-slate-200">{(selectedNode.error_rate * 100).toFixed(2)}%</span>
              </div>
              {selectedNode.cpu_usage !== null && (
                <div className="flex justify-between">
                  <span className="text-slate-400">CPU Usage</span>
                  <span className="font-semibold text-slate-200">{selectedNode.cpu_usage.toFixed(1)}%</span>
                </div>
              )}
              {selectedNode.memory_usage !== null && (
                <div className="flex justify-between">
                  <span className="text-slate-400">Memory Usage</span>
                  <span className="font-semibold text-slate-200">{selectedNode.memory_usage.toFixed(1)}%</span>
                </div>
              )}
            </div>

            <div className="mt-4 border-t border-slate-800 pt-3 text-xs">
              <div className="font-semibold text-slate-300">Upstream Callers</div>
              <div className="mt-1 text-slate-400">
                {selectedNode.upstream_services.length ? selectedNode.upstream_services.join(', ') : 'None (Entry Service)'}
              </div>
              <div className="mt-3 font-semibold text-slate-300">Downstream Dependencies</div>
              <div className="mt-1 text-slate-400">
                {selectedNode.downstream_services.length ? selectedNode.downstream_services.join(', ') : 'None (Leaf Service)'}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
