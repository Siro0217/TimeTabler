import Mathlib.Combinatorics.SimpleGraph.Coloring
import Mathlib.Combinatorics.SimpleGraph.Finite

/-!
# M6: Kiểm chứng hình thức cận trên sắc số χ(G) ≤ Δ(G) + 1
Chứng minh bằng quy nạp trên tập đỉnh đã tô (mô phỏng thuật toán tô màu tham lam).
-/

open Finset

variable {V : Type*} [Fintype V] [DecidableEq V]

/-- Với mọi tập đỉnh `s` tồn tại phép tô màu trong `Fin (Δ+1)` hợp lệ trên các cạnh trong `s`. -/
theorem exists_partial_coloring (G : SimpleGraph V) [DecidableRel G.Adj] (s : Finset V) :
    ∃ f : V → Fin (G.maxDegree + 1),
      ∀ u ∈ s, ∀ v ∈ s, G.Adj u v → f u ≠ f v := by
  induction s using Finset.induction_on with
  | empty => exact ⟨fun _ => 0, fun u hu => absurd hu (not_mem_empty u)⟩
  | @insert a s _ha ih =>
    obtain ⟨f, hf⟩ := ih
    have hcard : ((G.neighborFinset a).image f).card
        < (univ : Finset (Fin (G.maxDegree + 1))).card := by
      calc ((G.neighborFinset a).image f).card
          ≤ (G.neighborFinset a).card := card_image_le
        _ = G.degree a := G.card_neighborFinset_eq_degree a
        _ ≤ G.maxDegree := G.degree_le_maxDegree a
        _ < G.maxDegree + 1 := Nat.lt_succ_self _
        _ = (univ : Finset (Fin (G.maxDegree + 1))).card := by simp
    have hne : ((univ : Finset (Fin (G.maxDegree + 1))) \ (G.neighborFinset a).image f).Nonempty := by
      apply Finset.card_pos.1
      rw [Finset.card_sdiff (subset_univ _)]
      omega
    obtain ⟨c, hc⟩ := hne
    have hc : c ∉ (G.neighborFinset a).image f := (mem_sdiff.1 hc).2
    have key : ∀ w, G.Adj a w → c ≠ f w := by
      intro w hw hcw
      apply hc
      rw [hcw]
      exact mem_image_of_mem f ((G.mem_neighborFinset a w).2 hw)
    refine ⟨Function.update f a c, ?_⟩
    intro u hu v hv huv
    by_cases hua : u = a <;> by_cases hva : v = a
    · rw [hua, hva] at huv
      exact absurd huv (G.loopless a)
    · rw [hua] at huv ⊢
      rw [Function.update_same, Function.update_noteq hva]
      exact key v huv
    · rw [hva] at huv ⊢
      rw [Function.update_same, Function.update_noteq hua]
      exact (key u (G.symm huv)).symm
    · have hu' : u ∈ s := (mem_insert.1 hu).resolve_left hua
      have hv' : v ∈ s := (mem_insert.1 hv).resolve_left hva
      rw [Function.update_noteq hua, Function.update_noteq hva]
      exact hf u hu' v hv' huv

/-- Định lý M6: χ(G) ≤ Δ(G) + 1. -/
theorem chromatic_le_maxDegree_add_one (G : SimpleGraph V) [DecidableRel G.Adj] :
    G.Colorable (G.maxDegree + 1) := by
  obtain ⟨f, hf⟩ := exists_partial_coloring G univ
  exact ⟨SimpleGraph.Coloring.mk f fun {u v} huv => hf u (mem_univ u) v (mem_univ v) huv⟩

omit [Fintype V] [DecidableEq V] in
/-- Cận dưới: mọi clique có kích thước ≤ số màu của mọi phép tô hợp lệ (ω(G) ≤ χ(G)). -/
theorem clique_card_le_of_colorable (G : SimpleGraph V) {s : Finset V}
    (hs : G.IsClique (s : Set V)) {n : ℕ} (hc : G.Colorable n) : s.card ≤ n :=
  hs.card_le_of_colorable hc
