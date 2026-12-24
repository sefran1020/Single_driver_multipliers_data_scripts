# English summary of the protocols

The protocols were written in Spanish, and the hashes in the `cierre-previo.json` files refer to the Spanish files. This summary was written on 23 December 2026 for readers of the archive. It adds no rule. The hashes and dates were recorded on the authors' computer; no protocol was deposited in a public registry.

## `datos/sexta-ronda/protocolo.md` (3 December 2026)

**E1, faults followed by optimization, eight bits.** The 120 eight-bit defects of the generated bank, in four variants of the faulty netlist: N (as injected), S (`strash`), D (`strash; dc2`) and R (`resyn2` in full). All 65,536 operand pairs are evaluated. For each candidate node: whether it is rectifiable; whether the 4, 8 and 16 nearest legal signals allow a repair; and the smallest support of up to three legal signals, with a limit of 300,000 branches per node.

| Result in both D and R | Reading fixed in advance |
|---|---|
| Gap of at least 24 of 120, and at least 30% of it without a restoration | Sustained: the loss of signals does not depend on the repair being the inverse of the fault |
| Gap of at least 24, and less than 30% without a restoration | Limited: the repair is still a restoration |
| Gap below 24 in D or R | Withdrawn |

The protocol gives no derivation for 24 and 30%. The distance rule for the windows was added after two test cases and before the batch.

**E2, rectifiability at sixteen bits.** One SAT query of 60 s for each supplied node of 117 generated and 12 public defects.

**E3, exploratory public panel.** 12 defects in two designs, enumeration and selector on the expanded pool, 20 s, acceptance by SAT equivalence.

**E3b, confirmatory panel.** 108 defects in 18 other designs, none run before. Hypothesis: the selector verifies more defects than enumeration in 20 s. Exact two-sided sign test on discordant defects at 0.05, and a sign test on designs. The advantage is claimed only if the first test is significant and the second points the same way.

**E3c, ABC.** `runeco` on the same defects, nodes, signals, limit and acceptance. The differences in information and start-up are declared. Descriptive.

**E3d, 60 s.** Pairs of defect and method not verified in 20 s are started again with 60 s. No other limit is tried.

**E3e, selector without ranking.** Same defects, 20 s and restarts with 60 s. Descriptive.

**E4, public designs optimized after injection.** 120 defects in variants D and R. AND nodes are scanned by simulation and up to twelve SAT queries until three are confirmed. The selector, enumeration and ABC then get those nodes and 20 s. Results are reported as they come.

## `datos/revision-integracion/e5/protocolo.md` (22 December 2026)

**E5, search on the eight-bit gap.** Written when the gap was known and before any search on it. 27 defects in D and 30 in R, one node per defect and every legal signal. Selector, selector without ranking and enumeration, 20 s and restarts with 60 s. An advantage of the selector is claimed only if the sign test at 20 s gives p < 0.05 in both variants.

## `datos/revision-integracion/e6/protocolo.md` (23 December 2026)

Three controls written after an internal review, when all the results above were known. Same code, environment, limit of 20 s and acceptance.

**E6a.** ABC on the 180 cases of E4 with a confirmed node. The specification is the healthy netlist optimized with the same script as the faulty one. Descriptive; if ABC verifies any case, the article reports both configurations.

**E6b.** The 108 defects of E3b with the altered node moved to the first place. The advantage of the selector over enumeration is said to hold only if the sign test on defects gives p < 0.05 and the test on designs points the same way.

**E6c.** Ranking without merging, constant removal or pruning, on the 108 defects of E3b. Descriptive.
