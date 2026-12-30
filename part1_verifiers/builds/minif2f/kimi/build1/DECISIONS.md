aime_1994_p3: Takes the integer part with `⌊f 94⌋` before the integer remainder; the recurrence determines this value integrally.
algebra_cubrtrp1oncubrtreq3_rcubp1onrcubeq5778: Uses real `rpow` for the one-third powers; no separate nonzero hypothesis is added because the reciprocal condition excludes zero.
algebra_ineq_nto1onlt2m1on: Interprets `n^(1/n)` as real `rpow`, with positivity of the natural number explicit.
amc12a_2019_p12: Uses `Real.logb` for all logarithms and retains positivity and exclusion of base 1.
amc12a_2020_p10: Uses real `Real.logb` on the positive natural `n` and base-10 `Nat.digits` for the digit sum; the given equation already characterizes the unique solution.
amc12a_2020_p7: Encodes the surface area directly as `2*7^2 + 4*∑i^2`: the exposed upward and bottom faces each have total area `7^2`.
amc12a_2021_p18: Takes `f : ℚ → ℚ`, quantifies multiplicativity only over positive rationals, and casts prime natural numbers to rationals.
amc12a_2021_p25: Uses `Nat.divisors` and real `rpow` for the cube root; strict comparison with every other positive integer also encodes uniqueness, and the answer is the base-10 digit sum.
amc12a_2021_p9: Evaluates the product identity in `ℕ`; the natural subtraction on the right is nontruncating because `3^128 > 2^128`.
amc12b_2002_p4: Represents integrality of the rational sum by an integer cast to `ℚ`; option (E) being not true is stated as `¬ n > 84`.
imo_1982_p1: Uses `f : ℕ → ℕ`, restricts the recurrence to positive inputs, and writes the two permitted differences as two subtraction-free equations.
induction_pord1p1on2powklt5on2: Uses a real finite product over `Finset.Icc 1 n` to preserve ordinary reciprocals.
induction_prod1p1onk3le3m1onn: Uses a real finite product over `Finset.Icc 1 n` so the upper bound has real, not truncating, subtraction.
mathd_algebra_158: Writes the consecutive even and odd sums explicitly over `ℤ` and assumes the first even integer is even.
mathd_algebra_275: Uses real `rpow` both for the fourth root and for the real exponents.
mathd_algebra_314: Uses `ℚ` so the reciprocal powers retain their rational values.
mathd_algebra_342: Represents an arithmetic series by first term `a`, difference `d`, and sums of `a+d*i` over zero-based finite ranges.
mathd_numbertheory_618: Uses `IsLeast` on positive naturals whose two polynomial values have `Nat.gcd > 1`; natural subtraction is safe on that domain.
algebra_apbon2pownleqapownpbpowon2: Keeps the natural exponent and real positive bases exactly as stated.
algebra_sum1onsqrt2to1onsqrt10000lt198: Uses `Finset.Icc (2 : ℕ) 10000` and casts each index to `ℝ` before taking its square root.
amc12_2000_p6: States obtainability by existence of two distinct primes strictly between 4 and 18, and evaluates the subtraction in `ℤ` to avoid truncation.
amc12a_2008_p25: Indexes the real sequences by `ℕ`, imposes the recurrence for `n ≥ 1`, and states answer (D) as `1 / 2^98`.
amc12a_2020_p15: Uses `IsGreatest` over distances `dist z w` between complex roots of the two equations.
amc12a_2021_p14: Interprets every logarithm with `Real.logb`, casting finite-sum indices and bases to `ℝ`.
amc12a_2021_p22: Asserts that each listed cosine is a root of the monic cubic; three such root equations suffice to characterize its coefficients without a separate polynomial variable.
amc12b_2020_p21: Counts the set of positive naturals with `Set.ncard`, using exact rational division and casting the real square-root floor to `ℚ`.
amc12b_2020_p22: Uses `IsGreatest (Set.range ...)` for the real maximum and real `rpow` for `2^t` and `4^t`.
imo_1962_p2: States the solution as set equality with `Set.Ico`; explicit radicand conditions prevent `Real.sqrt`'s totalization at negative inputs from adding solutions.
imo_1974_p3: Uses natural binomial coefficients and a finite sum from 0 through `n`; the natural type also includes every integer `n ≥ 0`.
mathd_algebra_113: Uses `IsMinOn` on all reals to state that 7 minimizes the quadratic.
mathd_algebra_129: Uses real inverses in the given equation; no nonzero hypothesis is needed because the equation itself rules out zero.
mathd_algebra_170: Counts the integer solution set with `Set.ncard`, casting integers to `ℝ` for `|x-2| ≤ 5.6`.
mathd_algebra_289: Casts the root equations to `ℤ` to avoid natural subtraction, while positivity of `t` and `t < k` gives positivity and distinctness of both roots.
mathd_algebra_313: Uses complex variables and `Complex.I`, retaining `V = I*Z` and the two given values.
mathd_algebra_332: Formalizes the geometric mean as `Real.sqrt (x*y)` without adding unstated positivity assumptions on the real numbers.
mathd_algebra_354: Writes the arithmetic sequence as `a + (n-1)*d`, so the 7th, 11th, and 21st terms use offsets 6, 10, and 20.
mathd_algebra_412: Chooses `x` to be the larger number and therefore interprets the stated difference as `x-y=11`.
mathd_numbertheory_227: Introduces total milk and coffee amounts and the family size; positivity of both totals represents the nonzero ingredients, and the two eight-ounce balance equations determine the family size.
mathd_numbertheory_233: Quantifies a residue `b` below `11^2` and uses `Nat.ModEq`, so the conclusion asserts the requested unique representative.
mathd_numbertheory_447: Filters `Finset.Icc 0 50` by divisibility by 3 and sums each natural's units digit `n % 10`.
mathd_numbertheory_451: States that the nice numbers in 2010–2019 are exactly `{2016}`, which is equivalent to saying their sum is 2016 and avoids imposing a decidability construction on the unbounded existential.
mathd_numbertheory_457: Uses `IsLeast` for the least positive natural whose factorial is divisible by 80325.
mathd_numbertheory_483: Uses Mathlib's zero-based `Nat.fib`; its 100th value is precisely the 100th term of the displayed sequence beginning `1,1`.
mathd_numbertheory_5: Restricts to naturals (equivalent to integers above 10) and uses `IsLeast` with existential square and cube roots.
mathd_numbertheory_711: Uses `IsLeast` over all sums arising from positive natural pairs with the specified gcd and lcm.
mathd_numbertheory_728: Computes in `ℕ`; subtraction is nontruncating since `29^13 > 5^13`.
numbertheory_2pownm1prime_nprime: Uses natural primality and positivity, where the subtraction in `2^n-1` is nontruncating.
numbertheory_fxeq4powxp6powxp9powx_f2powmdvdf2pown: Inlines `f` as a natural-number expression and states divisibility of `f(2^m)` into `f(2^n)` for positive `m ≤ n`.
