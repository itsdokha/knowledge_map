"use client";

import { useMemo } from "react";
import dagre from "@dagrejs/dagre";
import { Background, Controls, Handle, MarkerType, Position, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { STATES, TYPES } from "@/lib/states";

const NODE_W = 210;
const NODE_H = 72;

function ElementNode({ data }) {
  const meta = STATES[data.state] || STATES.not_studied;
  return (
    <div className={`km-node ${data.selected ? "selected" : ""} ${data.next ? "next" : ""} ${data.type === "topic" ? "topic" : "sub"}`}
      style={{ borderColor: meta.color }}>
      <Handle type="target" position={Position.Top} />
      <span className="km-node-icon" style={{ background: meta.color }} aria-label={meta.label}>{meta.icon}</span>
      <span className="km-node-text">
        <small>{TYPES[data.type]}{data.next ? " · следующий шаг" : ""}</small>
        {data.title}
      </span>
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}

const nodeTypes = { element: ElementNode };

function layout(elements, dependencies) {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: "TB", nodesep: 28, ranksep: 56, marginx: 20, marginy: 20 });
  g.setDefaultEdgeLabel(() => ({}));
  elements.forEach((e) => g.setNode(e.id, { width: NODE_W, height: NODE_H }));
  dependencies.forEach((d) => g.setEdge(d.source, d.target));
  dagre.layout(g);
  return Object.fromEntries(elements.map((e) => {
    const p = g.node(e.id);
    return [e.id, { x: p.x - NODE_W / 2, y: p.y - NODE_H / 2 }];
  }));
}

export default function CourseGraph({ elements, dependencies, selectedId, nextId, onSelect }) {
  const { nodes, edges } = useMemo(() => {
    const visible = elements.filter((e) => e.type !== "section");
    const ids = new Set(visible.map((e) => e.id));
    const byId = Object.fromEntries(elements.map((e) => [e.id, e]));

    const prereqEdges = dependencies
      .filter((d) => ids.has(d.elementId) && ids.has(d.prerequisiteId))
      .map((d) => ({ source: d.prerequisiteId, target: d.elementId, kind: "prereq" }));
    const childEdges = visible
      .filter((e) => e.parentId && ids.has(e.parentId) && byId[e.parentId].type !== "section")
      .map((e) => ({ source: e.parentId, target: e.id, kind: "child" }));
    const all = [...prereqEdges, ...childEdges];
    const pos = layout(visible, all);

    return {
      nodes: visible.map((e) => ({
        id: e.id,
        type: "element",
        position: pos[e.id],
        data: { ...e, selected: e.id === selectedId, next: e.id === nextId },
      })),
      edges: all.map((edge, i) => ({
        id: `${edge.kind}-${i}`,
        source: edge.source,
        target: edge.target,
        type: "smoothstep",
        markerEnd: edge.kind === "prereq" ? { type: MarkerType.ArrowClosed, color: "#7d8a99" } : undefined,
        style: edge.kind === "prereq" ? { stroke: "#7d8a99", strokeWidth: 1.5 } : { stroke: "#b5bfca", strokeDasharray: "4 4" },
      })),
    };
  }, [elements, dependencies, selectedId, nextId]);

  return (
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: 0.12, maxZoom: 1.15 }}
      nodesDraggable={false} nodesConnectable={false} minZoom={0.3} proOptions={{ hideAttribution: true }}
      onNodeClick={(_, node) => onSelect(node.id)}>
      <Background gap={24} color="#e3e7ec" />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}
