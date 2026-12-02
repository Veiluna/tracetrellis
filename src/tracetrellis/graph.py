"""Order-independent parent relationships. Cycles never recurse."""
def key(span):
    return (span["run_id"], span["trace_id"], span["span_id"])


def forest(spans):
    index = {key(span): span for span in spans}
    nodes, orphans, cycles = [], [], set()
    for identity, span in sorted(index.items()):
        path, positions = [], {}
        current = identity
        orphan = None
        while current in index:
            if current in positions:
                cycles.add(tuple(sorted(path[positions[current]:])))
                break
            positions[current] = len(path)
            path.append(current)
            parent = index[current].get("parent_id")
            if not parent:
                break
            candidate = (current[0], current[1], parent)
            if candidate not in index:
                orphan = candidate
                break
            current = candidate
        parent = span.get("parent_id")
        if parent and (identity[0], identity[1], parent) not in index:
            orphans.append({"span": list(identity), "missing_parent": parent})
        cyclic = current in positions and len(path) > 0 and index[path[-1]].get("parent_id") and (path[-1][0], path[-1][1], index[path[-1]]["parent_id"]) in positions
        nodes.append({"run_id": identity[0], "trace_id": identity[1], "span_id": identity[2], "parent_id": parent, "depth": None if cyclic else len(path) - 1, "orphan_ancestor": list(orphan) if orphan else None})
    return {"nodes": nodes, "orphans": orphans, "cycles": [[list(k) for k in group] for group in sorted(cycles)]}


def visible_diagnostics(spans, visible):
    """Diagnose the full run/trace graph, then limit displayed evidence."""
    selected = {key(span) for span in visible}
    graph = forest(spans)
    return {
        "nodes": [node for node in graph["nodes"] if key(node) in selected],
        "orphans": [orphan for orphan in graph["orphans"] if tuple(orphan["span"]) in selected],
        "cycles": [cycle for cycle in graph["cycles"] if any(tuple(member) in selected for member in cycle)],
    }
