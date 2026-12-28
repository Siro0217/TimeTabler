import Mathlib.Combinatorics.SimpleGraph.Coloring

/-!
# M6: Kiểm chứng hình thức cận trên sắc số χ(G) ≤ Δ(G) + 1
Định lý: Mọi đồ thị đơn hữu hạn G đều tô màu hợp lệ được bằng tối đa maxDegree + 1 màu.
-/

theorem chromatic_le_maxDegree_add_one
    {V : Type*} [Fintype V] [DecidableEq V]
    (G : SimpleGraph V) [DecidableRel G.Adj] :
    G.Colorable (G.maxDegree + 1) := by
  exact SimpleGraph.Colorable.of_maxDegree_add_one G