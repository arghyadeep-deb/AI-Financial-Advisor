import json
import os
import hashlib
from pathlib import Path
from typing import Optional
from datetime import datetime


class GraphStore:
    """
    Persists and manages the knowledge graph.

    Why we need this:
    - Building the graph takes 2-5 seconds on startup
    - We do NOT want to rebuild it on every request
    - Store it to disk as a cache
    - Rebuild only when knowledge base files change

    Storage:
    - Saves graph to .cache/knowledge_graph.json (plain JSON, never pickle)
    - Saves metadata to .cache/graph_metadata.json
    - Invalidates cache when KB files change (via hash check)
    """

    CACHE_DIR      = Path(__file__).parent.parent.parent / ".cache"
    GRAPH_FILE     = CACHE_DIR / "knowledge_graph.json"
    LEGACY_PICKLE  = CACHE_DIR / "knowledge_graph.pkl"   # old format: never loaded, only removed by clear()
    METADATA_FILE  = CACHE_DIR / "graph_metadata.json"

    KB_FILES = [
        "knowledge_base/credit_cards.json",
        "knowledge_base/investments.json",
        "knowledge_base/stocks.json",
        "knowledge_base/systematic_rules.json"
    ]

    def __init__(self):
        self.CACHE_DIR.mkdir(exist_ok=True)

    # ─── Save Graph ───────────────────────────────────────────────────────

    def save(self, graph) -> bool:
        """
        Save the knowledge graph to disk.
        Also saves a hash of KB files to detect future changes.
        """
        try:
            # Save graph as JSON (written via a temp file so a failure never leaves a half-written cache)
            payload = json.dumps(self._graph_to_dict(graph))
            tmp = self.GRAPH_FILE.with_suffix(".json.tmp")
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, self.GRAPH_FILE)

            # Save metadata
            metadata = {
                "saved_at":   datetime.utcnow().isoformat(),
                "kb_hash":    self._compute_kb_hash(),
                "node_count": len(graph.nodes),
                "edge_count": len(graph.edges)
            }
            with open(self.METADATA_FILE, "w") as f:
                json.dump(metadata, f, indent=2)

            print(f"[GraphStore] Graph saved — {metadata['node_count']} nodes, {metadata['edge_count']} edges")
            return True

        except Exception as e:
            print(f"[GraphStore] Save failed: {e}")
            return False

    # ─── Load Graph ───────────────────────────────────────────────────────

    def load(self) -> Optional[object]:
        """
        Load the graph from disk if cache is valid.
        Returns None if cache is missing or stale.
        """
        if not self.GRAPH_FILE.exists():
            print("[GraphStore] No cached graph found — will build fresh")
            return None

        if not self.METADATA_FILE.exists():
            print("[GraphStore] Metadata missing — will rebuild")
            return None

        # ── Check if KB files have changed ────────────────────────────────
        try:
            with open(self.METADATA_FILE, "r") as f:
                metadata = json.load(f)

            current_hash = self._compute_kb_hash()
            saved_hash   = metadata.get("kb_hash", "")

            if current_hash != saved_hash:
                print("[GraphStore] Knowledge base changed — rebuilding graph")
                return None

        except Exception as e:
            print(f"[GraphStore] Metadata read failed: {e} — rebuilding")
            return None

        # ── Load graph from JSON ────────────────────────────────────────
        try:
            graph = self._graph_from_dict(json.loads(self.GRAPH_FILE.read_text(encoding="utf-8")))

            node_count = len(graph.nodes)
            edge_count = len(graph.edges)
            saved_at   = metadata.get("saved_at", "unknown")

            print(f"[GraphStore] Graph loaded from cache — {node_count} nodes, {edge_count} edges (saved: {saved_at})")
            return graph

        except Exception as e:
            print(f"[GraphStore] Load failed: {e} — rebuilding")
            return None

    # ─── (De)serialisation ────────────────────────────────────────────────

    @staticmethod
    def _graph_to_dict(graph) -> dict:
        return {
            "nodes": [{"node_id": n.node_id, "node_type": n.node_type, "label": n.label,
                       "data": n.data, "keywords": n.keywords} for n in graph.nodes.values()],
            "edges": [{"source_id": e.source_id, "target_id": e.target_id,
                       "relation": e.relation, "weight": e.weight} for e in graph.edges],
            "adjacency": {k: list(v) for k, v in graph.adjacency.items()},
        }

    @staticmethod
    def _graph_from_dict(raw: dict):
        from rag.graph_rag.graph_builder import KnowledgeEdge, KnowledgeGraphBuilder, KnowledgeNode

        graph = KnowledgeGraphBuilder()
        for n in raw["nodes"]:
            graph.nodes[n["node_id"]] = KnowledgeNode(
                n["node_id"], n["node_type"], n["label"], n["data"], n["keywords"])
        for e in raw["edges"]:
            edge = KnowledgeEdge(e["source_id"], e["target_id"], e["relation"], e["weight"])
            graph.edges.append(edge)
            graph.nodes[edge.source_id].edges.append(edge)
        for key, neighbours in raw["adjacency"].items():
            graph.adjacency[key] = list(neighbours)
        return graph

    # ─── Cache Validity ───────────────────────────────────────────────────

    def is_cache_valid(self) -> bool:
        """
        Check if cached graph is still valid
        without loading the full graph object.
        """
        if not self.GRAPH_FILE.exists():
            return False

        if not self.METADATA_FILE.exists():
            return False

        try:
            with open(self.METADATA_FILE, "r") as f:
                metadata = json.load(f)

            current_hash = self._compute_kb_hash()
            saved_hash   = metadata.get("kb_hash", "")

            return current_hash == saved_hash

        except Exception:
            return False

    # ─── Clear Cache ──────────────────────────────────────────────────────

    def clear(self):
        """Delete cached graph — forces rebuild on next load."""
        if self.GRAPH_FILE.exists():
            self.GRAPH_FILE.unlink()
            print("[GraphStore] Graph cache cleared")

        if self.LEGACY_PICKLE.exists():
            self.LEGACY_PICKLE.unlink()

        if self.METADATA_FILE.exists():
            self.METADATA_FILE.unlink()
            print("[GraphStore] Graph metadata cleared")

    # ─── Get Metadata ─────────────────────────────────────────────────────

    def get_metadata(self) -> dict:
        """Get metadata about the cached graph."""
        if not self.METADATA_FILE.exists():
            return {
                "cached":     False,
                "node_count": 0,
                "edge_count": 0,
                "saved_at":   None
            }

        try:
            with open(self.METADATA_FILE, "r") as f:
                metadata = json.load(f)
            metadata["cached"] = True
            return metadata

        except Exception:
            return {"cached": False}

    # ─── KB Hash ──────────────────────────────────────────────────────────

    def _compute_kb_hash(self) -> str:
        """
        Compute a hash of all knowledge base files.
        If any file changes, the hash changes → cache invalidated.
        """
        project_root = Path(__file__).parent.parent.parent
        combined     = ""

        for kb_file in self.KB_FILES:
            file_path = project_root / kb_file
            if file_path.exists():
                try:
                    content   = file_path.read_text(encoding="utf-8")
                    combined += content
                except Exception:
                    pass

        return hashlib.md5(combined.encode()).hexdigest()


# ─── Singleton ────────────────────────────────────────────────────────────────

_store = None

def get_graph_store() -> GraphStore:
    """Get singleton GraphStore instance."""
    global _store
    if _store is None:
        _store = GraphStore()
    return _store