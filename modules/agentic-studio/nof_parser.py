"""
NOF Parser — Parse .nof.md workflow definitions into executable objects.

NOF (Node-Orchestration Format) is a markdown-based workflow definition format.
It uses YAML frontmatter for metadata and structured sections for nodes/edges.
"""

import json
import re
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class WorkflowNode:
    id: str
    name: str
    agent: str = ""          # agent type or model ID
    model: str = ""          # opus/sonnet/haiku/gemini-*/local
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    prompt_template: str = ""
    color: str = "blue"      # purple/blue/green/amber per model
    config: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


@dataclass
class WorkflowEdge:
    source: str
    target: str
    condition: str = ""
    edge_type: str = "sequential"  # sequential/conditional/parallel

    def to_dict(self):
        return asdict(self)


@dataclass
class Workflow:
    id: str = ""
    name: str = ""
    description: str = ""
    version: str = "1.0"
    routing: str = "sequential"  # sequential/hierarchical/dynamic
    nodes: List[WorkflowNode] = field(default_factory=list)
    edges: List[WorkflowEdge] = field(default_factory=list)
    state_schema: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "routing": self.routing,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "state_schema": self.state_schema,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Workflow":
        return cls(
            id=d.get("id", ""),
            name=d.get("name", ""),
            description=d.get("description", ""),
            version=d.get("version", "1.0"),
            routing=d.get("routing", "sequential"),
            nodes=[WorkflowNode(**n) for n in d.get("nodes", [])],
            edges=[WorkflowEdge(**e) for e in d.get("edges", [])],
            state_schema=d.get("state_schema", {}),
            metadata=d.get("metadata", {}),
        )


@dataclass
class ValidationResult:
    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class NOFParser:
    """Parse .nof.md files into Workflow objects."""

    def parse(self, content: str) -> Workflow:
        """Parse NOF markdown content into a Workflow."""
        wf = Workflow(id=str(uuid.uuid4())[:8])

        # Extract YAML frontmatter
        fm = self._parse_frontmatter(content)
        wf.name = fm.get("name", "Untitled Workflow")
        wf.description = fm.get("description", "")
        wf.version = fm.get("version", "1.0")
        wf.routing = fm.get("routing", "sequential")
        wf.metadata = fm.get("metadata", {})

        # Extract nodes from ## Nodes section
        wf.nodes = self._parse_nodes(content)

        # Extract edges from ## Edges or Mermaid section
        wf.edges = self._parse_edges(content, wf.nodes)

        # State schema
        wf.state_schema = fm.get("state_schema", {})

        return wf

    def parse_file(self, path: str) -> Workflow:
        with open(path) as f:
            content = f.read()
        wf = self.parse(content)
        wf.metadata["source_file"] = str(path)
        return wf

    def validate(self, wf: Workflow) -> ValidationResult:
        errors = []
        warnings = []

        if not wf.name:
            errors.append("Workflow must have a name")
        if not wf.nodes:
            errors.append("Workflow must have at least one node")

        node_ids = {n.id for n in wf.nodes}

        # Check edges reference valid nodes
        for e in wf.edges:
            if e.source not in node_ids:
                errors.append(f"Edge source '{e.source}' not found in nodes")
            if e.target not in node_ids:
                errors.append(f"Edge target '{e.target}' not found in nodes")

        # Check for orphan nodes (no incoming/outgoing edges)
        connected = set()
        for e in wf.edges:
            connected.add(e.source)
            connected.add(e.target)
        orphans = node_ids - connected
        if orphans and len(wf.nodes) > 1:
            warnings.append(f"Orphan nodes (no edges): {', '.join(orphans)}")

        # Check for cycles in sequential mode
        if wf.routing == "sequential":
            if self._has_cycle(wf.nodes, wf.edges):
                errors.append("Sequential workflow has cycles")

        # Check nodes have prompts
        for n in wf.nodes:
            if not n.prompt_template:
                warnings.append(f"Node '{n.name}' has no prompt template")

        return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)

    def to_nof(self, wf: Workflow) -> str:
        """Serialize a Workflow back to NOF markdown."""
        lines = []
        lines.append("---")
        lines.append(f"name: {wf.name}")
        lines.append(f"description: {wf.description}")
        lines.append(f"version: {wf.version}")
        lines.append(f"routing: {wf.routing}")
        lines.append("---")
        lines.append("")
        lines.append(f"# {wf.name}")
        lines.append("")
        if wf.description:
            lines.append(wf.description)
            lines.append("")

        lines.append("## Nodes")
        lines.append("")
        for n in wf.nodes:
            lines.append(f"### {n.name}")
            lines.append(f"- **ID**: `{n.id}`")
            lines.append(f"- **Agent**: {n.agent or 'default'}")
            lines.append(f"- **Model**: {n.model or 'auto'}")
            if n.inputs:
                lines.append(f"- **Inputs**: {', '.join(n.inputs)}")
            if n.outputs:
                lines.append(f"- **Outputs**: {', '.join(n.outputs)}")
            if n.prompt_template:
                lines.append(f"- **Prompt**: {n.prompt_template}")
            lines.append("")

        lines.append("## Edges")
        lines.append("")
        lines.append("```mermaid")
        lines.append("graph TD")
        for e in wf.edges:
            label = f"|{e.condition}|" if e.condition else ""
            style = "-->" if e.edge_type == "sequential" else "-.->'"
            lines.append(f"    {e.source} {style} {label} {e.target}")
        lines.append("```")

        return "\n".join(lines) + "\n"

    # --- Private helpers ---

    def _parse_frontmatter(self, content: str) -> dict:
        match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if not match:
            return {}
        fm = {}
        for line in match.group(1).strip().split("\n"):
            if ":" in line:
                key, val = line.split(":", 1)
                val = val.strip().strip('"').strip("'")
                fm[key.strip()] = val
        return fm

    def _parse_nodes(self, content: str) -> List[WorkflowNode]:
        nodes = []
        # Look for ### headers in ## Nodes section
        nodes_section = re.search(r"## Nodes\s*\n(.*?)(?=\n## |\Z)", content, re.DOTALL)
        if not nodes_section:
            return nodes

        section_text = nodes_section.group(1)
        node_blocks = re.split(r"\n### ", section_text)

        for block in node_blocks:
            block = block.strip()
            if not block:
                continue
            lines = block.split("\n")
            name = lines[0].strip()
            node = WorkflowNode(
                id=self._extract_field(block, "ID", name.lower().replace(" ", "_")),
                name=name,
                agent=self._extract_field(block, "Agent", ""),
                model=self._extract_field(block, "Model", ""),
                prompt_template=self._extract_field(block, "Prompt", ""),
            )

            inputs = self._extract_field(block, "Inputs", "")
            if inputs:
                node.inputs = [i.strip() for i in inputs.split(",")]
            outputs = self._extract_field(block, "Outputs", "")
            if outputs:
                node.outputs = [o.strip() for o in outputs.split(",")]

            # Color by model
            m = node.model.lower()
            if "opus" in m:
                node.color = "purple"
            elif "gemini" in m or "cloud" in m:
                node.color = "amber"
            elif "haiku" in m or "flash" in m or "lite" in m:
                node.color = "green"
            else:
                node.color = "blue"

            nodes.append(node)

        return nodes

    def _parse_edges(self, content: str, nodes: List[WorkflowNode]) -> List[WorkflowEdge]:
        edges = []

        # Try mermaid block
        mermaid = re.search(r"```mermaid\s*\n(.*?)```", content, re.DOTALL)
        if mermaid:
            for line in mermaid.group(1).split("\n"):
                line = line.strip()
                # Match: A --> B or A -.-> B or A -->|condition| B
                m = re.match(r"(\w+)\s*(-+\.?->?'?)\s*(?:\|(.+?)\|)?\s*(\w+)", line)
                if m:
                    src, arrow, cond, tgt = m.groups()
                    etype = "conditional" if "-.->" in arrow else "sequential"
                    edges.append(WorkflowEdge(
                        source=src, target=tgt,
                        condition=cond or "",
                        edge_type=etype,
                    ))

        # Fallback: ## Edges section with list items
        if not edges:
            edges_section = re.search(r"## Edges\s*\n(.*?)(?=\n## |\Z)", content, re.DOTALL)
            if edges_section:
                for line in edges_section.group(1).split("\n"):
                    m = re.match(r"\s*-\s*(\w+)\s*->\s*(\w+)(?:\s*\((.+?)\))?", line)
                    if m:
                        edges.append(WorkflowEdge(
                            source=m.group(1), target=m.group(2),
                            condition=m.group(3) or "",
                        ))

        # Fallback: auto-chain sequential nodes
        if not edges and len(nodes) > 1:
            for i in range(len(nodes) - 1):
                edges.append(WorkflowEdge(
                    source=nodes[i].id,
                    target=nodes[i + 1].id,
                ))

        return edges

    def _extract_field(self, block: str, field_name: str, default: str = "") -> str:
        pattern = rf"\*\*{field_name}\*\*:\s*`?([^`\n]+)`?"
        m = re.search(pattern, block)
        if m:
            return m.group(1).strip()
        return default

    def _has_cycle(self, nodes: List[WorkflowNode], edges: List[WorkflowEdge]) -> bool:
        """Detect cycles using DFS."""
        adj: Dict[str, List[str]] = {n.id: [] for n in nodes}
        for e in edges:
            if e.source in adj:
                adj[e.source].append(e.target)

        visited = set()
        rec_stack = set()

        def dfs(node):
            visited.add(node)
            rec_stack.add(node)
            for neighbor in adj.get(node, []):
                if neighbor not in visited:
                    if dfs(neighbor):
                        return True
                elif neighbor in rec_stack:
                    return True
            rec_stack.discard(node)
            return False

        for n in adj:
            if n not in visited:
                if dfs(n):
                    return True
        return False
