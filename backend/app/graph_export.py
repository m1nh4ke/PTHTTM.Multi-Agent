"""Portable Neo4j knowledge snapshot without credentials or embedding arrays."""
import json
from pathlib import Path

from app.repositories import now


def export_knowledge_graph(repo, output_path):
    store = repo.knowledge_store
    if store is None:
        raise ValueError("Export graph cần KNOWLEDGE_BACKEND=neo4j.")
    rows = []
    # Fixed labels and indexed identities avoid scanning unrelated data in the server.
    for kind in ("GlucoDocument", "GlucoSection", "GlucoChunk", "GlucoConcept"):
        nodes_for_label = store._read(f"""MATCH (n:{kind} {{namespace:$namespace}})
            WHERE n.id IS NOT NULL
            RETURN 'node' AS kind, labels(n) AS labels,
                   n {{.*, embedding:null, local_path:null}} AS props""")
        rows.extend(nodes_for_label)
        if kind == "GlucoConcept" or not nodes_for_label:
            continue
        rows.extend(store._read(f"""UNWIND $ids AS id
            MATCH (a:{kind} {{namespace:$namespace, id:id}})
                  -[r:HAS_SECTION|HAS_CHUNK|NEXT|MENTIONS]->(b)
            WHERE b.namespace=$namespace
              AND (b:GlucoDocument OR b:GlucoSection OR b:GlucoChunk OR b:GlucoConcept)
            RETURN 'edge' AS kind, {{labels:labels(a), id:a.id}} AS source,
                   {{labels:labels(b), id:b.id}} AS target, type(r) AS relationship""",
            ids=[row["props"]["id"] for row in nodes_for_label]))
    def label(labels):
        return next(item for item in labels if item.startswith("Gluco"))
    nodes, edges = [], []
    for row in rows:
        if row["kind"] == "node":
            props = {key: value for key, value in row["props"].items() if key not in {"embedding", "local_path"}}
            kind = label(row["labels"])
            nodes.append({"id": kind + ":" + props["id"], "label": kind, "properties": props})
        else:
            source, target = row["source"], row["target"]
            edges.append({"source": label(source["labels"]) + ":" + source["id"],
                          "target": label(target["labels"]) + ":" + target["id"], "type": row["relationship"]})
    nodes.sort(key=lambda n: n["id"])
    edges.sort(key=lambda e: (e["source"], e["type"], e["target"]))
    graph = {"schema_version": 1, "exported_at": now(), "backend": "neo4j", "namespace": store.namespace,
             "scope": "all_versions_in_namespace", "embeddings_included": False,
             "node_count": len(nodes), "edge_count": len(edges), "nodes": nodes, "edges": edges}
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
    return {"file": str(path.resolve()), "nodes": len(nodes), "edges": len(edges)}
