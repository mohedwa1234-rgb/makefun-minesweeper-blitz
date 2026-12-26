"""Minesweeper Logic Blitz solver (make.fun bounty entry).

For each partial board, count unknown cells that are mines in every valid
placement of exactly M mines consistent with all revealed digits, and those
that are safe in every valid placement.

Method (exact, no heuristics in the answer):
  * Unknown cells next to a digit (the frontier) are split into connected
    components that share no digit; components are independent except for
    the total mine count M.
  * Each component is solved by search with unit propagation (a digit whose
    remaining need is 0 forces its cells safe; need == remaining cells
    forces them mines), branching on the smallest digit constraint, and
    re-splitting the remainder whenever it disconnects.
  * For each component we keep, per possible mine total k, which cells can
    be a mine / can be safe in some placement with k mines (bitmasks over
    k).  Existence per k is all the forced-cell question needs.
  * Components and the unconstrained unknown cells (next to no digit) are
    combined against the exact total M to decide which cells are forced.

I/O: in grading, read the batch from $MAKEFUN_INPUT_DIR/<id>.in (fallback
/input) and write $MAKEFUN_OUTPUT_DIR/<id>.out (fallback /output).  When no
input file is present, read stdin and write stdout (local sample check).
"""

import os
import sys
from itertools import combinations

sys.setrecursionlimit(10000)

# Re-split the remaining frontier during search only above this size;
# below it, plain branching is cheaper than the split check.
_SPLIT_MIN = 10
# Branch by enumerating the mine subsets of the smallest constraint when
# it has at most this many cells; otherwise branch on a single cell.
_SUBSET_MAX = 6


def _bits(mask):
    while mask:
        b = mask & -mask
        yield b
        mask ^= b


class _Saturated(Exception):
    """Raised when a component search has proven all it needs to prove."""


def _check_saturated(acc):
    feasible = acc[3]
    if feasible and (acc[0] & feasible) == feasible:
        mine, safe = acc[1], acc[2]
        for cell in mine:
            if not (mine[cell] & feasible) or not (safe[cell] & feasible):
                return
        raise _Saturated


def _combine(results):
    """Combine independent sub-results.

    Each result is (possible_k_mask, mine_dict, safe_dict) where dict values
    are bitmasks over that subproblem's mine total k.  Returns the combined
    result with k = sum of subproblem totals.
    """
    possible, mine, safe = results[0]
    for p2, m2, s2 in results[1:]:
        # Convolution of possible-total bitmasks.
        conv = 0
        mm = p2
        while mm:
            b = mm & -mm
            conv |= possible << (b.bit_length() - 1)
            mm ^= b
        # Cells of the left part: their k shifts by any total of the right.
        new_mine = {}
        new_safe = {}
        for cell, km in mine.items():
            if not km:
                new_mine[cell] = 0
                continue
            acc = 0
            while km:
                b = km & -km
                acc |= p2 << (b.bit_length() - 1)
                km ^= b
            new_mine[cell] = acc
        for cell, km in safe.items():
            if not km:
                new_safe[cell] = 0
                continue
            acc = 0
            while km:
                b = km & -km
                acc |= p2 << (b.bit_length() - 1)
                km ^= b
            new_safe[cell] = acc
        for cell, km in m2.items():
            if not km:
                new_mine[cell] = 0
                continue
            acc = 0
            while km:
                b = km & -km
                acc |= possible << (b.bit_length() - 1)
                km ^= b
            new_mine[cell] = acc
        for cell, km in s2.items():
            if not km:
                new_safe[cell] = 0
                continue
            acc = 0
            while km:
                b = km & -km
                acc |= possible << (b.bit_length() - 1)
                km ^= b
            new_safe[cell] = acc
        possible, mine, safe = conv, new_mine, new_safe
    return possible, mine, safe


def _search(unassigned, cons, assigned_mine, assigned_safe, acc):
    """Depth-first search accumulating into acc = [possible, mine, safe].

    cons is a tuple of (mask, need) over subsets of `unassigned`.
    assigned_* are cells already fixed on this path within the root
    subproblem that owns acc.
    """
    # --- unit propagation -------------------------------------------------
    while True:
        forced_mine = 0
        forced_safe = 0
        for mask, need in cons:
            if need == 0:
                forced_safe |= mask
            elif need < 0:
                return  # contradiction
            else:
                size = mask.bit_count()
                if need == size:
                    forced_mine |= mask
                elif need > size:
                    return  # contradiction
        if forced_mine & forced_safe:
            return
        if not (forced_mine | forced_safe):
            break
        assigned_mine |= forced_mine
        assigned_safe |= forced_safe
        both = forced_mine | forced_safe
        unassigned &= ~both
        new_cons = []
        seen = {}
        for mask, need in cons:
            inter = mask & forced_mine
            if inter:
                need -= inter.bit_count()
            mask &= ~both
            if mask:
                prev = seen.get(mask)
                if prev is None:
                    seen[mask] = need
                    new_cons.append((mask, need))
                elif prev != need:
                    return  # same cells, different need: contradiction
            elif need != 0:
                return
        cons = tuple(new_cons)
        if not unassigned:
            break

    if not unassigned:
        if cons:
            return  # leftover constraints cannot be met (need != 0)
        k_bit = 1 << assigned_mine.bit_count()
        acc[0] |= k_bit
        mine, safe = acc[1], acc[2]
        m = assigned_mine
        while m:
            b = m & -m
            mine[b.bit_length() - 1] |= k_bit
            m ^= b
        m = assigned_safe
        while m:
            b = m & -m
            safe[b.bit_length() - 1] |= k_bit
            m ^= b
        if acc[3]:
            acc[4] += 1
            if acc[4] & 255 == 0:
                _check_saturated(acc)
        return

    if not cons:
        # Remaining cells are unconstrained: any number of mines among them.
        n = unassigned.bit_count()
        base = assigned_mine.bit_count()
        possible_rem = ((1 << (n + 1)) - 1) << base
        acc[0] |= possible_rem
        mine, safe = acc[1], acc[2]
        mine_bits = possible_rem & ~ (1 << base)          # k >= base+1
        safe_bits = possible_rem & ~ (1 << (base + n))    # k <= base+n-1
        for b in _bits(unassigned):
            cell = b.bit_length() - 1
            mine[cell] |= mine_bits
            safe[cell] |= safe_bits
        for b in _bits(assigned_mine):
            cell = b.bit_length() - 1
            mine[cell] |= possible_rem
        for b in _bits(assigned_safe):
            cell = b.bit_length() - 1
            safe[cell] |= possible_rem
        return

    # --- re-split if the remainder disconnected ---------------------------
    if unassigned.bit_count() > _SPLIT_MIN:
        parts = _split(unassigned, cons)
        if len(parts) > 1:
            results = [_solve_component(u, c) for u, c in parts]
            if any(r[0] == 0 for r in results):
                return
            possible_rem, mine_rem, safe_rem = _combine(results)
            base = assigned_mine.bit_count()
            possible = possible_rem << base
            acc[0] |= possible
            mine, safe = acc[1], acc[2]
            for cell, km in mine_rem.items():
                mine[cell] |= km << base
            for cell, km in safe_rem.items():
                safe[cell] |= km << base
            for b in _bits(assigned_mine):
                cell = b.bit_length() - 1
                mine[cell] |= possible
            for b in _bits(assigned_safe):
                cell = b.bit_length() - 1
                safe[cell] |= possible
            _check_saturated(acc)
            return

    # --- branch on the smallest constraint --------------------------------
    best_mask, best_need, best_size = 0, 0, 99
    for mask, need in cons:
        size = mask.bit_count()
        if size < best_size:
            best_mask, best_need, best_size = mask, need, size
            if size == 2:
                break

    if best_size <= _SUBSET_MAX:
        cells = [b.bit_length() - 1 for b in _bits(best_mask)]
        branches = []
        for combo in combinations(cells, best_need):
            m = 0
            for cell in combo:
                m |= 1 << cell
            branches.append((m, best_mask ^ m))
    else:
        # Single-cell branch: pick the cell of this constraint that appears
        # in the most constraints (most constraining first).
        best_cell, best_deg = 0, -1
        for b in _bits(best_mask):
            deg = 0
            for mask, _need in cons:
                if mask & b:
                    deg += 1
            if deg > best_deg:
                best_cell, best_deg = b, deg
        branches = [(best_cell, 0), (0, best_cell)]

    for branch_mine, branch_safe in branches:
        both = branch_mine | branch_safe
        new_cons = []
        seen = {}
        ok = True
        for mask, need in cons:
            inter = mask & branch_mine
            if inter:
                need -= inter.bit_count()
            mask &= ~both
            if mask:
                if need < 0 or need > mask.bit_count():
                    ok = False
                    break
                prev = seen.get(mask)
                if prev is None:
                    seen[mask] = need
                    new_cons.append((mask, need))
                elif prev != need:
                    ok = False
                    break
            elif need != 0:
                ok = False
                break
        if ok:
            _search(unassigned & ~both, tuple(new_cons),
                    assigned_mine | branch_mine,
                    assigned_safe | branch_safe, acc)


def _split(unassigned, cons):
    """Split (unassigned, cons) into connected parts sharing no constraint."""
    parent = list(range(len(cons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    first = [-1] * unassigned.bit_length()
    for i, (mask, _need) in enumerate(cons):
        m = mask
        while m:
            b = m & -m
            cell = b.bit_length() - 1
            m ^= b
            f = first[cell]
            if f < 0:
                first[cell] = i
            else:
                ri, rf = find(i), find(f)
                if ri != rf:
                    parent[ri] = rf
    groups = {}
    for i, (mask, need) in enumerate(cons):
        r = find(i)
        g = groups.get(r)
        if g is None:
            groups[r] = [mask, [(mask, need)]]
        else:
            g[0] |= mask
            g[1].append((mask, need))
    parts = [(cells, tuple(c)) for cells, c in groups.values()]
    covered = 0
    for cells, _c in parts:
        covered |= cells
    rest = unassigned & ~covered
    if rest:
        parts.append((rest, ()))
    return parts


def _solve_component(unassigned, cons, feasible_mask=0):
    cells = [b.bit_length() - 1 for b in _bits(unassigned)]
    acc = [0, dict.fromkeys(cells, 0), dict.fromkeys(cells, 0),
           feasible_mask, 0]
    try:
        _search(unassigned, cons, 0, 0, acc)
    except _Saturated:
        # Every feasible total is achievable and every cell was seen both
        # as a mine and as safe at a feasible total: no cell is forced,
        # and totals outside the feasible set cannot join a global
        # placement, so truncating to the feasible set is exact for the
        # caller's combination step.
        acc[0] &= feasible_mask
        for cell in acc[1]:
            acc[1][cell] &= feasible_mask
            acc[2][cell] &= feasible_mask
    return acc[0], acc[1], acc[2]


def _solve_board(rows, total_mines):
    """rows: list of bytes.  Returns (forced_mines, forced_safe)."""
    height = len(rows)
    width = len(rows[0]) if height else 0

    # Index unknown cells in a grid; collect digit constraints as bitmasks
    # over unknown indices.
    grid = [[-1] * width for _ in range(height)]
    n_unknown = 0
    for r in range(height):
        row = rows[r]
        grow = grid[r]
        for c in range(width):
            if row[c] == 63:  # '?'
                grow[c] = n_unknown
                n_unknown += 1

    cons_by_mask = {}
    frontier_mask = 0
    for r in range(height):
        row = rows[r]
        r_lo = r - 1 if r > 0 else 0
        r_hi = r + 2 if r + 2 <= height else height
        for c in range(width):
            ch = row[c]
            if ch == 63:
                continue
            need = ch - 48
            c_lo = c - 1 if c > 0 else 0
            c_hi = c + 2 if c + 2 <= width else width
            mask = 0
            for rr in range(r_lo, r_hi):
                grow = grid[rr]
                for cc in range(c_lo, c_hi):
                    idx = grow[cc]
                    if idx >= 0:
                        mask |= 1 << idx
            if mask:
                prev = cons_by_mask.get(mask)
                if prev is None:
                    cons_by_mask[mask] = need
                    frontier_mask |= mask
                elif prev != need:
                    return 0, 0  # inconsistent; spec guarantees none
            elif need != 0:
                return 0, 0

    unconstrained = n_unknown - frontier_mask.bit_count()
    cons = tuple(cons_by_mask.items())

    # Prepare components (local cell ids), solve all but the largest
    # exactly, then solve the largest with a saturation early-exit against
    # the exact set of totals the rest of the board can complement.
    prepared = []  # (full_mask, local_cons, n_cells)
    if cons:
        for cells_mask, part_cons in _split(frontier_mask, cons):
            local = {}
            m = cells_mask
            while m:
                b = m & -m
                local[b.bit_length() - 1] = len(local)
                m ^= b
            local_cons = []
            for mask, need in part_cons:
                lmask = 0
                m = mask
                while m:
                    b = m & -m
                    lmask |= 1 << local[b.bit_length() - 1]
                    m ^= b
                local_cons.append((lmask, need))
            prepared.append(((1 << len(local)) - 1, tuple(local_cons),
                             len(local)))

    components = [None] * len(prepared)  # (possible, mine, safe, n_cells)
    if prepared:
        largest = max(range(len(prepared)), key=lambda i: prepared[i][2])
        fill = 1  # achievable totals of other components (bitmask)
        for i, (full, local_cons, ncells) in enumerate(prepared):
            if i == largest:
                continue
            possible, mine, safe = _solve_component(full, local_cons)
            components[i] = (possible, mine, safe, ncells)
            conv = 0
            mm = possible
            while mm:
                b = mm & -mm
                conv |= fill << (b.bit_length() - 1)
                mm ^= b
            fill = conv
        # Other components plus unconstrained cells can fill any total in
        # [s, s+unconstrained] for each achievable other-total s.
        fill_expanded = 0
        mm = fill
        while mm:
            b = mm & -mm
            s0 = b.bit_length() - 1
            fill_expanded |= ((1 << (unconstrained + 1)) - 1) << s0
            mm ^= b
        full, local_cons, ncells = prepared[largest]
        feasible_mask = 0
        for k in range(ncells + 1):
            rest = total_mines - k
            if rest >= 0 and (fill_expanded >> rest) & 1:
                feasible_mask |= 1 << k
        possible, mine, safe = _solve_component(full, local_cons,
                                                feasible_mask)
        components[largest] = (possible, mine, safe, ncells)

    if any(p == 0 for p, _m, _s, _n in components):
        return 0, 0

    # Prefix/suffix convolutions of component possible-total masks.
    ncomp = len(components)
    prefix = [1]
    for possible, _m, _s, _n in components:
        conv = 0
        mm = possible
        while mm:
            b = mm & -mm
            conv |= prefix[-1] << (b.bit_length() - 1)
            mm ^= b
        prefix.append(conv)
    suffix = [1] * (ncomp + 1)
    for i in range(ncomp - 1, -1, -1):
        conv = 0
        mm = components[i][0]
        while mm:
            b = mm & -mm
            conv |= suffix[i + 1] << (b.bit_length() - 1)
            mm ^= b
        suffix[i] = conv

    total_possible = prefix[ncomp]
    # Feasible numbers of mines among unconstrained cells.
    feasible_u = [total_mines - s for s in range(total_possible.bit_length())
                  if (total_possible >> s) & 1
                  and 0 <= total_mines - s <= unconstrained]
    if not feasible_u:
        return 0, 0

    forced_mines = 0
    forced_safe = 0

    for i, (possible, mine, safe, ncells) in enumerate(components):
        # Totals achievable by the other components.
        other = 0
        mm = suffix[i + 1]
        while mm:
            b = mm & -mm
            other |= prefix[i] << (b.bit_length() - 1)
            mm ^= b
        # k of this component is globally feasible iff some other-total s
        # and some u in [0, unconstrained] give k + s + u == total_mines,
        # i.e. s in [total_mines-k-unconstrained, total_mines-k].
        feasible_k = 0
        mm = possible
        while mm:
            b = mm & -mm
            k = b.bit_length() - 1
            lo = total_mines - k - unconstrained
            hi = total_mines - k
            if hi >= 0:
                lo = max(lo, 0)
                window = (other >> lo) & ((1 << (hi - lo + 1)) - 1)
                if window:
                    feasible_k |= b
            mm ^= b
        for cell in range(ncells):
            can_mine = mine.get(cell, 0) & feasible_k
            can_safe = safe.get(cell, 0) & feasible_k
            if can_mine and not can_safe:
                forced_mines += 1
            elif can_safe and not can_mine:
                forced_safe += 1

    if unconstrained:
        if all(u == unconstrained for u in feasible_u):
            forced_mines += unconstrained
        elif all(u == 0 for u in feasible_u):
            forced_safe += unconstrained
        # Otherwise each unconstrained cell can be either (some feasible
        # split puts >=1 mine among them and some leaves >=1 safe), except
        # the single-cell case already covered by the two branches above.

    return forced_mines, forced_safe


def solve_batch(data):
    tokens = data.split()
    if not tokens:
        return ""
    pos = 0
    t = int(tokens[pos])
    pos += 1
    out_lines = []
    for _ in range(t):
        r = int(tokens[pos])
        _c = int(tokens[pos + 1])
        m = int(tokens[pos + 2])
        pos += 3
        rows = tokens[pos:pos + r]
        pos += r
        mines, safe = _solve_board(rows, m)
        out_lines.append("%d %d" % (mines, safe))
    return "\n".join(out_lines) + "\n"


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        names = [n for n in os.listdir(input_dir) if n.endswith(".in")]
    except OSError:
        names = []
    if names:
        os.makedirs(output_dir, exist_ok=True)
        for name in sorted(names):
            with open(os.path.join(input_dir, name), "rb") as fh:
                data = fh.read()
            result = solve_batch(data)
            out_name = name[:-3] + ".out"
            with open(os.path.join(output_dir, out_name), "w") as fh:
                fh.write(result)
    else:
        data = sys.stdin.buffer.read()
        sys.stdout.write(solve_batch(data))


if __name__ == "__main__":
    main()
