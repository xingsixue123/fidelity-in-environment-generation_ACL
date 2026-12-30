P01: Encoded conjugacy as `∃ g, b * a = g * (a * b) * g⁻¹`; this is the standard conjugation relation up to replacing `g` by `g⁻¹`.
P02: Used `Real.log` and real exponent `^` (`Real.rpow`), with the series indexed by all of `ℕ`; the exceptional terms at 0 and 1 are finite and do not affect divergence.
P03: Used Mathlib's `Sylow p G` type for Sylow subgroups and included explicitly that the chosen prime divides `Fintype.card G`.
P04: Formulated `ℤ[i]` as `GaussianInt`, `i` as `⟨0,1⟩`, and expressed "field of order 2" as `IsField` together with a ring equivalence to `ZMod 2`.
P05: Interpreted "primitive root modulo p" as `orderOf (a : ZMod p) = p - 1`, and used natural-number division `(p - 1) / 2` under the hypothesis `p = 4*t + 3`.
P06: Took `q` to be the literal subtype map from `A` to the image subtype `p '' A`, so openness is with respect to the subspace topology on `p '' A`.
P07: Represented `S_3` as `Equiv.Perm (Fin 3)` and "nonabelian" as the existence of a noncommuting pair.
P08: Extended a modulus defined on `(0,∞)` to a total `μ : ℝ → ℝ`, imposing positivity, strict monotonicity, continuity, and the zero right-limit only on `(0,∞)`; the inequality is required at distinct points.
P09: Took the derivatives at `x` as explicit values `fd` and `gd`, and used the punctured-neighborhood filter `nhdsWithin x {x}ᶜ` for the limit.
P10: Used `Sylow p G` and stated uniqueness as equality of the underlying subgroups for every Sylow `p`-subgroup `Q`.
P11: Stated existence of a normal Sylow 5-subgroup and, separately, a normal Sylow 7-subgroup, as a conjunction.
P12: As in P05, primitive root is expressed by `orderOf` in `ZMod p`, with the prime written as `p = 4*t + 1`.
P13: Represented `f'` by an explicit function with `HasDerivAt f (f' x) x` for every `x > 0`; the limit hypotheses are at `Filter.atTop`.
P14: Used Mathlib's `IsSimpleGroup` predicate for "simple".
P15: Required `0 < m` to avoid the zero/constant-degree edge case; "distinct roots" is `p.roots.toFinset.card = m`, and common roots are stated via `IsRoot` for `p` and its derivative.
P16: Interpreted infinite order as Mathlib's convention `orderOf x = 0`, and distinctness of all powers as injectivity of `fun n : ℤ => x ^ n`.
P17: Stated boundedness of `E` and uniform continuity explicitly with absolute values, and concluded an explicit absolute-value bound for `f` on `E`.
P18: Identified the rotation subgroup with `Subgroup.zpowers (DihedralGroup.r 1)` and stated maximality by saying any subgroup containing it is itself or `⊤`.
P19: Interpreted "continuous third derivative" as `ContDiff ℝ 3 f` and used `deriv (deriv (deriv f))` for `f'''`.
P20: Stated the nontrivial direction: convergence of `p` implies convergence of the rearranged sequence; the converse fails for non-surjective injections.
P21: Expressed "cannot be the set-theoretic union" using `(Set.univ : Set V) ≠ ⋃ i, (W i : Set V)`, not the algebraic supremum of subspaces.
P22: Used `NormalSpace X` and required the neighborhoods of the two closed sets to have disjoint closures.
P23: Corrected the summation index to `d`, interpreted `Λ` by Mathlib's standard `ArithmeticFunction.vonMangoldt`, and cast the Möbius values from `ℤ` to `ℝ` before multiplying by `Real.log`.
P24: Stated both `IsField` and a cardinality witness via a type equivalence of the quotient with `Fin n → ZMod p`; the latter has `p^n` elements.
P25: `SeparableSpace` is Mathlib's countable-dense-subset condition; nonemptiness of each open set was added because a disjoint family containing many empty opens need not be countable.
P26: Used Mathlib's `Subring F`, which already contains the identity, and concluded `IsDomain S` for the subring type.
P27: Used `CharP F p` with `p ≠ 0` and restricted `n` to positive integers, as in the statement.
P28: Expressed invariance of `null (T - λI)` by saying every `v` killed by `T - λI` has `S v` killed by it, for arbitrary `λ`.
P29: Added `IsConnected Ω`; without connectedness a holomorphic self-map can behave differently on different components. "Linear" is encoded as `φ z = a*z+b` on `Ω`, and the map into `Ω` is stated by `Set.MapsTo`.
P30: Interpreted "relatively prime" over the field `ℚ` using `IsCoprime` in `Polynomial ℚ`, and expanded `P_n` as the finite sum `∑_{i=0}^{n-1} (i+1) X^i`.
P31: Used rational numbers directly: `¬ ∃ q : ℚ, q^2 = 12`.
P32: Worked in a commutative ring because Mathlib's ideal product and quotient setup are formulated there; the residue is the image under `Ideal.Quotient.mk (I * J)`.
P33: Used Mathlib's `MonoidAlgebra R G` as the group ring and stated centrality by commuting with every element of the ring.
P34: Used `CommGroup` for "abelian group" and stated cyclicity as existence of an element whose order is the full cardinality.
P35: Formalized `|z_j| = 1` as `‖z_j‖ = 1` in `ℂ`.
P36: Kept the statement set-theoretic: connectedness of `A ∪ ⋃ i, B i` under connectedness of `A` and each `B i` and nonempty intersections with `A`.
P37: Interpreted "proper subset" as `A ≠ Set.univ` and `B ≠ Set.univ`, and wrote the deleted product as `(Set.univ : Set (X × Y)) \ (A ×ˢ B)`.
P38: Stated that the inverse map is a homomorphism by the equation `(a*b)⁻¹ = a⁻¹*b⁻¹`; abelian is the commutation equation.
P39: Used Mathlib's `Topology.IsQuotientMap`; fibers are `p ⁻¹' {y}`, and connectedness of `X` and `Y` is connectedness of their universal sets.
P40: Formalized "regular" as `RegularSpace X` together with `T1Space X`; Mathlib's `RegularSpace` alone does not imply that distinct points are separable.
P41: Used `GaussianInt` and a natural prime `q` with `q % 4 = 3`; "field with q² elements" is `IsField` plus a type equivalence of the quotient with `ZMod q × ZMod q`.
P42: Took `n : ℤ` to match the number-theoretic integer statement, with coprimality expressed as `Nat.Coprime n.natAbs (p*q)`, and the conclusion as an equality in `ZMod (p*q)`.
P43: Stated the two equivalences as a conjunction: commutativity iff conjugation returns `x`, iff the commutator is `1`.
P44: Interpreted "no proper subgroups" as "no nontrivial proper subgroups"; because the trivial group would otherwise be a counterexample, `Nontrivial G` was added. Cyclicity is expressed by a generator of prime order.
P45: Used a natural exponent `n` with `1 < n`, exactly as the fixed positive integer in the exercise.
P46: Used `AddSubgroup ℚ` for additive subgroups of the rationals and expressed the reciprocal closure condition for every nonzero element of the subgroup.
P47: Interpreted "every vector is an eigenvector" as applying to nonzero vectors, and concluded `T` is a scalar multiple of the identity linear map.
P48: Encoded the improper integral `∫_0^∞ sin x / x dx` as the limit of interval integrals `∫_0^R` as `R → ∞`.
P49: Stated the center identity by membership: an element of `G × H` is central iff its two coordinates are central.
P50: Used a multiplicative equivalence `σ : G ≃* G`, the fixed-point-free condition `σ g = g ↔ g = 1`, and the involution condition as `σ (σ g) = g`.
P51: Used `Summable` for series convergence over `ℕ`, with the nonnegativity hypothesis on all terms.
P52: Since "segment" can include unbounded intervals, used nonempty open `Set.OrdConnected` subsets of `ℝ` as the open intervals, indexed by a countable type and pairwise disjoint with union `U`.
P53: Added `IsConnected Ω`; without it the assertion fails on disconnected open sets. The constant imaginary part is expressed by `(f z).im = c`.
P54: Formalized "limit point" as `AccPt x (Filter.principal s)` for every infinite subset `s`, and "separable" as `TopologicalSpace.SeparableSpace X`.
P55: Used indices `Finset.Icc 1 n` and functions on `ℕ` whose values beyond `n` are irrelevant, making the finite weighted Cauchy-Schwarz inequality explicit.
P56: Interpreted infinitely differentiable as `ContDiff ℝ ⊤ f` and used `iteratedDeriv n f x` for the positive-order derivative.
P57: Required `H.index = n` with `0 < n` to express finite index `n`, and concluded `K.index ≤ Nat.factorial n` for a normal subgroup `K ≤ H`.
P58: Used the product topology on `∀ i, X i` and ordinary sequences indexed by `ℕ`; convergence is exactly convergence of every coordinate projection.
P59: Identified `𝔽₂` with `ZMod 2` and stated `Irreducible (X^2 + X + 1)` in `Polynomial (ZMod 2)`.
P60: As in P03, used `Sylow p G` and included the divisibility condition for the chosen prime; the order is `312`.
