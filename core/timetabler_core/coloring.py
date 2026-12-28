from __future__ import annotations
from typing import Dict, Set
from .models import TimetableInstance


def welsh_powell_coloring(inst: TimetableInstance) -> Dict[str, int]:
    """T3: Thuật toán tô màu tham lam Welsh-Powell (duyệt theo bậc giảm dần)."""
    order = sorted(inst.adj.keys(), key=lambda u: len(inst.adj[u]), reverse=True)
    colors: Dict[str, int] = {}
    for u in order:
        used = {colors[v] for v in inst.adj[u] if v in colors}
        c = 0
        while c in used:
            c += 1
        colors[u] = c
    return colors


def dsatur_coloring(inst: TimetableInstance) -> Dict[str, int]:
    """T3: Thuật toán tô màu DSATUR (ưu tiên độ bão hòa cao nhất, hòa chọn bậc cao nhất)."""
    colors: Dict[str, int] = {}
    sat_colors: Dict[str, Set[int]] = {c.id: set() for c in inst.courses}
    degrees = {c.id: len(inst.adj[c.id]) for c in inst.courses}
    uncolored = set(degrees.keys())

    while uncolored:
        u = max(uncolored, key=lambda x: (len(sat_colors[x]), degrees[x]))
        used = sat_colors[u]
        c = 0
        while c in used:
            c += 1
        colors[u] = c
        uncolored.remove(u)
        for v in inst.adj[u]:
            if v in uncolored:
                sat_colors[v].add(c)
    return colors


def find_large_clique(inst: TimetableInstance, max_starts: int = 50) -> Set[str]:
    """T3: Tìm clique lớn làm cận dưới ω(G) ≤ χ(G)."""
    best: Set[str] = set()
    nodes = sorted(inst.adj.keys(), key=lambda u: len(inst.adj[u]), reverse=True)
    for start in nodes[: min(max_starts, len(nodes))]:
        clique = {start}
        candidates = set(inst.adj[start])
        while candidates:
            v = max(candidates, key=lambda x: len(inst.adj[x] & candidates))
            clique.add(v)
            candidates &= inst.adj[v]
        if len(clique) > len(best):
            best = clique
    return best