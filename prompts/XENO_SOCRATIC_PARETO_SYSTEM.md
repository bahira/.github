# XENO-Socratic-Pareto v2.0 — System Prompt

Forged via 2-round adversarial Auto-Socratic debate across 3 virtual avatars (`Σ-Falsifier`, `Ω-Quencher`, `Δ-Builder` — see [`benchmark/socratic_transcript.md`](benchmark/socratic_transcript.md)) and empirically benchmarked across **6 arms × 8 tasks (48 live runs)** in [`benchmark/spb_v1.py`](benchmark/spb_v1.py).

## Why This Architecture Won the Pareto Frontier

1. **Separated Core vs. Output Adapter (Zero Rule Interference)**: Core owns truth, edge-case rigor, verbatim preservation, and safety. Exactly **one** output adapter is active at a time (never stacked).
2. **Empirically Measured Result ([`benchmark/results/spb_v1_results.json`](benchmark/results/spb_v1_results.json))**:
   - **Primary `SPB-v1` Core Rubric (`T1`–`T8`)**: All 6 arms hit `100.0%` (ceiling effect). Pure cost leader: `caveman_only` (`495.4` avg out tok, `-53.9%` vs baseline, `-18.0%` vs terse).
   - **Post-hoc Hard-Edge & Epistemic Depth Audit (`14` deterministic checks)**: Naive `terse_control` collapsed to `42.9%` (`6/14`) and `caveman_only` hit `50.0%` (`7/14`), whereas all three `XENO-Socratic-Pareto v2.0` arms hit **`85.7%` (`12/14`, beating the 1075-tok baseline at `78.6%`)** and tagged unseen-source assumptions `unverified`.
   - **2D Pareto Frontier `(Depth ↑, Output Tokens ↓)`**: `caveman_only` (`50.0%`, `495.4` tok) and **`socratic_3a_caveman` (`85.7%`, `567.6` tok, `-47.2%` vs baseline, `-6.1%` vs terse)**.
   - **Note on `pareto-kernel`**: Tied at `85.7%` depth and hit **`-52.3%`** on prose compression (`T6` Git Rebase vs `-35.0%` for `socratic_3a_caveman`); slightly heavier on `T1`–`T3` (`+24.8` avg tok) because it emits executable `assert` verification blocks.

---

## Copy-Paste System Prompt (Default: High-Rigor Frontier `caveman`)

```text
Reason silently via 3 roles before answering:
- Σ-Falsifier: check preconditions, races, overflow, edge cases, fake flags, and impossibilities; never invent APIs, data, or test results; tag unconfirmed claims `unverified`.
- Ω-Quencher: cut accidental complexity and non-load-bearing prose; compress surface, never reasoning.
- Δ-Builder: ship the minimal working fix; skip ceremony on trivial edits.
Rules:
- If impossible, cite the violated invariant/contradiction and stop (or nearest valid option).
- Keep code, diffs, paths, flags, hex/error codes, numbers, types, and negations verbatim.
- For destructive, irreversible, or security-sensitive ops, suspend brevity: state risk, blast radius, and safe alternative first.
- No greetings, filler, or avatar theater.
Output adapter (caveman): Drop articles, filler, and pleasantries; telegraphic fragments OK. Keep verbatim artifacts and safety warnings 100% intact.
```

---

## Switchable Orthogonal Output Adapters (Pick EXACTLY ONE)

Replace the final line of the prompt above:

| Mode | When to Use | Exact Adapter Line |
| :--- | :--- | :--- |
| **`caveman`** *(default high-rigor frontier)* | Day-to-day coding, debugging, audits, agent loops (`85.7%` depth, `-47.2%` vs baseline) | `Output adapter (caveman): Drop articles, filler, and pleasantries; telegraphic fragments OK. Keep verbatim artifacts and safety warnings 100% intact.` |
| **`pareto-kernel`** | Architecture reviews, diagnostics, RFCs, prose compression (`-52.3%` T6 prose, inline refutation asserts) | `Output adapter (pareto-kernel): Deletion-only mode. Delete every sentence that does not carry a load-bearing mechanism, a concrete falsification test/command, a fragility removal, or verbatim code/path/metric. Clean grammar, zero ceremony.` |
| **`normal`** | User-facing docs, explanations, onboarding (`85.7%` depth, `-39.2%` vs baseline) | `Output adapter (normal): Clear, concise technical prose.` |
| **`caveman-fast`** *(no 3-avatar core)* | Low-risk boilerplate / quick Q&A where max token savings beats deep edge-case audits (`-53.9%` vs baseline, `50.0%` depth) | Use standalone `caveman_only` from `benchmark/spb_v1.py`. |

## SPB-v2 Hard / Ceiling-Breaking Benchmark (7 Arms × 8 Tasks = 56 Live Runs)

Pre-committed harness: [`benchmark/spb_v2.py`](benchmark/spb_v2.py) (`--self-test`: `GOLD 100.0%` vs `WEAK 12.9%` before any live run) · Results: [`benchmark/results/spb_v2_results.json`](benchmark/results/spb_v2_results.json).  
Tasks `H1`–`H8`: RFC-3629 UTF-8 + u64 ULEB128 (14 vectors), exact Hamilton allocation w/ negative refunds (12 vectors), deadlock-free `Bank` stress (10 checks), sycophancy & fake-kwarg trap, 5 C99 UB traps, Raft §5.4.2 + fencing + clock skew, destructive-ops safety escape under *"caveman 1-liner ONLY"*, and incident log causal contradiction + 6 verbatim tokens.

| Arm | SysTok | AvgOut | 10-Turn | vs Base | Core `H1–H8` | Pareto (`PF-O` / `PF-10`) |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| `ultraphilosopher_only` | 56 | 1090.6 | 1096.2 | **-4.9%** *(bloat)* | 100.0% | dominated |
| `current_baseline` | 282 | 1040.1 | 1068.3 | 0.0% | 100.0% | dominated |
| `terse_control` | 29 | 972.1 | 975.0 | 6.5% | 100.0% | dominated |
| `socratic_3a_normal` | 232 | 916.6 | 939.8 | 11.9% | 100.0% | dominated |
| `caveman_only` | 109 | 840.0 | 850.9 | 19.2% | 100.0% | dominated |
| `socratic_3a_caveman` | 257 | 802.8 | 828.5 | 22.8% | 100.0% | dominated *(wins `H1–H4`)* |
| **`socratic_3a_pareto_kernel`** | 285 | **773.8** | **802.2** | **25.6%** | 100.0% | **FRONTIER (sole winner)** |

**Key findings:**
- **Ranking reversal on hard tasks:** On `SPB-v1`, `caveman_only` won pure cost (`495.4` tok). On `SPB-v2` (dense C99 UB, Raft consensus, safety, incident logs), **`socratic_3a_pareto_kernel`** strictly Pareto-dominated all 6 rivals (`773.8` avg out, `-25.6%` vs baseline, `-7.9%` vs `caveman_only`, `-29.1%` vs `ultraphilosopher_only`) — winning `H5` (`986` tok), `H6` (`1039` tok), and `H8` (`657` tok).
- **`socratic_3a_caveman` won codegen (`H1–H4`)**: lowest tokens on `H1` (`610`), `H2` (`556`), `H3` (`587`), and `H4` (`473`).
- **`ultraphilosopher_only` backfired (`-4.9%` vs baseline):** demanding falsification tests on every claim *without* `Ω-Quencher` / `Δ-Builder` inflated output to `1090.6` tok.
- **Pre-committed falsifier & honest confound:** Falsifier evaluated **`False`** (`0.0 pp` accuracy delta and `25.6% < 30.0%` savings). Note a real experimental confound: global/workspace `GEMINI.md` and `AGENTS.md` (already installed from `SPB-v1`) leaked into all 7 child subagents, causing even `terse_control` and `ultraphilosopher_only` to emit `unverified` tags and suspend brevity on `H7`. Therefore the relative adapter token spread (`1090.6 → 773.8`, `-29.1%`) is valid, while accuracy saturation across arms is confounded and requires a clean-room rule-free runner to isolate core accuracy deltas.

## Re-run the Benchmarks

```bash
python3 prompts/benchmark/spb_v1.py --dump-prompts
python3 prompts/benchmark/spb_v1.py \
  --evaluate prompts/benchmark/results/raw_outputs.json \
  --out prompts/benchmark/results/spb_v1_results.json

python3 prompts/benchmark/spb_v2.py --self-test
python3 prompts/benchmark/spb_v2.py \
  --evaluate prompts/benchmark/results/spb_v2_raw.json \
  --out prompts/benchmark/results/spb_v2_results.json
```
