"use client";
import { useState } from "react";
import {
  ArrowUpRight,
  BookOpen,
  Check,
  CircleDot,
  Layers3,
  ScanLine,
} from "lucide-react";

const nodes = [
  {
    label: "Your context",
    title: "A useful starting point.",
    detail:
      "Your current topic and recent learning history give each conversation context.",
    icon: Layers3,
  },
  {
    label: "Guided teaching",
    title: "Make the idea click.",
    detail:
      "Explore clear explanations and worked examples from the authored fractions catalog.",
    icon: BookOpen,
  },
  {
    label: "Verified practice",
    title: "Understanding needs evidence.",
    detail:
      "Explicitly assigned exercises use deterministic mathematical verification.",
    icon: ScanLine,
  },
  {
    label: "Learning history",
    title: "Pick up the thread.",
    detail:
      "Committed sessions and verified attempts stay in your own learning history.",
    icon: CircleDot,
  },
];

export function LearningMap() {
  const [active, setActive] = useState(1);
  return (
    <div
      className="learning-map"
      aria-label="Conceptual learning loop demonstration"
    >
      <div className="map-grid" aria-hidden="true" />
      <div className="map-coordinate">
        LEARNING, CONNECTED<span>01 — 04</span>
      </div>
      <svg className="map-lines" viewBox="0 0 560 500" aria-hidden="true">
        <ellipse
          cx="285"
          cy="245"
          rx="215"
          ry="174"
          transform="rotate(-24 285 245)"
        />
        <ellipse
          cx="285"
          cy="245"
          rx="170"
          ry="220"
          transform="rotate(-24 285 245)"
        />
        <path d="M105 131 Q284 90 449 169 Q465 320 310 392 Q96 355 105 131" />
        <path
          className="map-dash"
          d="M105 131 Q284 90 449 169 Q465 320 310 392 Q96 355 105 131"
        />
        <circle cx="285" cy="245" r="111" />
      </svg>
      <div className="map-core">
        <span className="map-core-label">AN IDEA BECOMES CLEAR</span>
        <div className="fraction-equation">
          <span>
            <b>1</b>
            <i />
            <b>2</b>
          </span>
          <em>=</em>
          <span>
            <b>2</b>
            <i />
            <b>4</b>
          </span>
        </div>
        <div className="fraction-pieces">
          <i />
          <i />
          <i />
          <i />
        </div>
        <span>Different pieces. Same whole.</span>
      </div>
      {nodes.map((node, index) => (
        <button
          key={node.label}
          className={`map-node map-node-${index} ${active === index ? "selected" : ""}`}
          onClick={() => setActive(index)}
          aria-pressed={active === index}
        >
          <node.icon size={16} strokeWidth={1.6} />
          <span>{node.label}</span>
          {active === index ? <Check size={13} /> : <ArrowUpRight size={13} />}
        </button>
      ))}
      <div className="map-caption" aria-live="polite">
        <span>0{active + 1}</span>
        <div>
          <strong>{nodes[active].title}</strong>
          <p>{nodes[active].detail}</p>
        </div>
      </div>
      <div className="map-demo-label">
        <i /> Interactive concept · not live student data
      </div>
    </div>
  );
}
