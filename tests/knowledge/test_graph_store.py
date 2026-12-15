"""GraphStore caches the knowledge graph as JSON; an old pickle cache is never loaded."""
import pickle

import pytest

from rag.graph_rag.graph_store import GraphStore


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(GraphStore, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(GraphStore, "GRAPH_FILE", tmp_path / "knowledge_graph.json")
    monkeypatch.setattr(GraphStore, "LEGACY_PICKLE", tmp_path / "knowledge_graph.pkl")
    monkeypatch.setattr(GraphStore, "METADATA_FILE", tmp_path / "graph_metadata.json")
    return GraphStore()


def _small_graph():
    from rag.graph_rag.graph_builder import KnowledgeGraphBuilder, KnowledgeNode

    g = KnowledgeGraphBuilder()
    g._add_node(KnowledgeNode("a", "card", "Card A", {"fee": 500, "tags": ["x"]}, ["travel"]))
    g._add_node(KnowledgeNode("b", "concept", "Rewards", {}, []))
    g._add_edge("a", "b", "has_benefit", 0.5)
    return g


def test_round_trip_preserves_graph(store):
    g = _small_graph()
    assert store.save(g) is True
    assert store.GRAPH_FILE.read_text(encoding="utf-8").lstrip().startswith("{")
    loaded = store.load()
    assert loaded is not None
    assert loaded.nodes.keys() == g.nodes.keys()
    assert loaded.nodes["a"].data == {"fee": 500, "tags": ["x"]} and loaded.nodes["a"].keywords == ["travel"]
    assert [(e.source_id, e.target_id, e.relation, e.weight) for e in loaded.edges] == [("a", "b", "has_benefit", 0.5)]
    assert loaded.nodes["a"].edges[0].relation == "has_benefit"
    assert dict(loaded.adjacency) == dict(g.adjacency)
    assert loaded.get_stats() == g.get_stats()


class _Boom:
    def __reduce__(self):
        return (_explode, ())


def _explode():
    raise AssertionError("pickle was loaded")


def test_legacy_pickle_cache_is_ignored_not_loaded(store):
    store.LEGACY_PICKLE.write_bytes(pickle.dumps(_Boom()))
    store.METADATA_FILE.write_text('{"kb_hash": "%s"}' % store._compute_kb_hash(), encoding="utf-8")
    assert store.load() is None          # rebuilt by the caller; the pickle is never opened
    assert store.is_cache_valid() is False
    store.clear()
    assert not store.LEGACY_PICKLE.exists()


def test_corrupt_json_cache_falls_back_to_rebuild(store):
    store.save(_small_graph())
    store.GRAPH_FILE.write_text("not json", encoding="utf-8")
    assert store.load() is None
