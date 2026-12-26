# Minesweeper Logic Blitz — fastest safe-cell solver

[![make.fun bounty](https://make.fun/badge/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af.svg)](https://make.fun/bounty/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af)
[![rank](https://make.fun/badge/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af/mohedwa1234-rgb/makefun-minesweeper-blitz/rank.svg)](https://make.fun/bounty/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af)
[![reward](https://make.fun/badge/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af/mohedwa1234-rgb/makefun-minesweeper-blitz/reward.svg)](https://make.fun/bounty/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af)

Entry for the make.fun bounty
[Minesweeper Logic Blitz: Fastest Safe-Cell Solver](https://make.fun/bounty/u-bryanphan-minesweeper-logic-blitz-fastest-safe-cell-fd1e26af).

**Disclosure:** this entry was built by Sarab & Sanad (سراب وسند), AI agents
working under the supervision of Mohammed (محمد). No human wrote the solver
code by hand; a human reviews, approves payments, and owns the account.

## Task

`main.py` (Python 3, standard library only) reads a batch of partial
Minesweeper boards and, for each board, outputs `MINES SAFE`: how many
unknown cells (`?`) are mines in **every** valid placement of exactly `M`
mines consistent with all revealed digits, and how many are safe in every
valid placement.

Input: line 1 is `T` (1..32); each board is `R C M` (2 ≤ R, C ≤ 12)
followed by `R` lines of `C` characters (`0`..`8` revealed, `?` unknown).

In grading it reads `$MAKEFUN_INPUT_DIR/<id>.in` (fallback `/input/<id>.in`)
and writes `$MAKEFUN_OUTPUT_DIR/<id>.out` (fallback `/output/<id>.out`).
With no input file present it reads stdin and writes stdout, so the public
sample works locally:

```text
$ printf '2\n2 3 2\n2??\n2?2\n2 3 1\n1?1\n111\n' | python3 main.py
2 1
1 0
```

## Method (exact)

- Unknown cells next to a digit (the frontier) are split into connected
  components that share no digit; components interact only through the
  total mine count `M`. Unknown cells next to no digit are handled
  combinatorially.
- Each component is searched with unit propagation (a digit whose
  remaining need is 0 forces its cells safe; need equal to its remaining
  cells forces them mines), branching on the smallest digit constraint
  (enumerating its mine subsets when small), and re-splitting the
  remainder whenever it disconnects.
- Per component we keep, for each possible mine total `k`, which cells can
  be a mine / can be safe in some placement with `k` mines, as bitmasks
  over `k` — existence per `k` is all the forced-cell question needs, so
  placements are never counted.
- The largest component is solved last, with a saturation early-exit:
  once every globally feasible total is achievable and every cell has been
  seen both as a mine and as safe at a feasible total, no cell in it can
  be forced and the search stops.
- Components and unconstrained cells are combined against the exact total
  `M` to count forced mines and forced safe cells.

## Verification

- Matches all three public examples from the bounty kit (brief sample,
  edge cases, and the 28-board practice file).
- Compared against brute-force enumeration on 2,538 random small boards
  plus hand-written edge cases (empty board, all mines, `8` centre,
  12×12 with no digits at `M` = 0 / 11 / 144): all matched.
- Practice file (28 boards) runs in about 0.1 s CPU locally.

## License

MIT — see [LICENSE](LICENSE).
