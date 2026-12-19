
import React from "react";

export default function HindsightMemory({ hindsight }) {
  if (!hindsight) return null;

  return (
    <div className="card space-y-4 p-4 border-primary/30">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">
          Hindsight AI Memory
        </h2>

        <span className={
          hindsight.connected
            ? "text-emerald-400"
            : "text-red-400"
        }>
          {hindsight.connected ? "Connected" : "Unavailable"}
        </span>
      </div>

      <p className="text-sm text-muted">
        Learning from previous incidents
      </p>

      <div className="rounded-lg bg-white/5 p-4">
        <h2 className="text-3xl font-bold text-violet-400">
          {hindsight.memories?.length || 0}
        </h2>
        <p>Historical memories retrieved</p>
      </div>

      <h3 className="font-semibold">Retrieved Memories</h3>

      {hindsight.memories?.length > 0 ? (
        hindsight.memories.map((memory, index) => (
          <div
            key={index}
            className="rounded-lg bg-white/5 p-3"
          >
            <strong>Memory {index + 1}</strong>
            <p className="mt-2 text-sm">{memory}</p>
          </div>
        ))
      ) : (
        <p className="text-muted">
          No relevant memories found.
        </p>
      )}

      {hindsight.reflection && (
        <div className="rounded-lg bg-primary/10 p-4">
          <h3 className="mb-2 font-semibold">
            AI Reflection
          </h3>
          <p className="whitespace-pre-wrap text-sm">
            {hindsight.reflection}
          </p>
        </div>
      )}

      <p className="text-xs text-amber-400">
        AI-generated insights require engineer verification.
      </p>
    </div>
  );
}
