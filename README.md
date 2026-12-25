# Tuna-9 benchmark data (Quantum Inspire)

Measured results of six [Metriq](https://github.com/unitaryfoundation/metriq-gym) benchmark configurations on **Tuna-9**, the free, publicly accessible 9-qubit superconducting quantum computer operated by QuTech (Delft) through Quantum Inspire. Raw counts, the exact circuits, and the code are included so the numbers can be recomputed or compared with later runs.

This is an independent measurement. It is not affiliated with or endorsed by QuTech or Metriq, and it is not part of the Metriq dataset.

## Results

43 circuits, 50,192 shots, measured 2026-12-24 22:57 to 2026-12-25 01:38 UTC. A perfect device would score 1 (BSEQ: 9).

| Benchmark | Score | Meaning |
|---|---|---|
| BSEQ | 9 of 9 qubits | All 12 couplers violate the CHSH inequality (S > 2), so all qubits form one entangled-pair network |
| Mirror circuits, 8 qubits, 4 layers (not a Metriq Score configuration) | 0.401 ± 0.005 | Polarization |
| Mirror circuits, 8 qubits, 64 layers | 0.0001 ± 0.0006 | No measurable signal at this depth |
| WIT, 7 qubits | 0.399 ± 0.005 | Expectation value |
| QFT, 4 qubits | 0.126 ± 0.048 | QED-C accuracy |
| QFT, 8 qubits | 0.001 ± 0.001 | No measurable signal at this size |

Uncertainties are those reported by metriq-gym. They cover shot noise or spread between circuits, not drift between days.

The weakest couplers were 5-7 (S = 2.17 ± 0.05) and 6-8 (S = 2.22 ± 0.05). At the time, the platform carried a notice that qubit Q7 was degraded by a two-level-system defect.

## Files

- `data/circuits.jsonl`: one JSON object per circuit, with the cQASM 3 source, shots, counts, finish time and platform job id. `counts` is indexed by the benchmark's classical bits, `counts_by_qubit` by physical qubit. In both, the rightmost character is index 0.
- `data/scores.json`: benchmark settings, scores, and scores of the same circuits on an ideal simulator.
- `data/chsh_by_edge.json`: CHSH value S for each coupler, with statistical uncertainty.
- `code/qim.py`: prepare, run and score. `code/order.py`: bit-order check. `code/requirements.txt`: versions.

## Method and limits

- Circuits and scoring come from metriq-gym 0.9.0. They were compiled with Qiskit 2.3.1 at optimization level 2, seed 20261225. Metriq has no Quantum Inspire integration; the adapter is in `code/qim.py`.
- No error mitigation and no qubit selection beyond the Qiskit transpiler's own layout choice, which had no calibration data.
- One run per benchmark on one night. These numbers do not describe day-to-day variation.
- The compiled QFT circuits contain more two-qubit gates than the inputs (34 against 12 at 4 qubits, 198 against 56 at 8 qubits) because of the native gate set and limited connectivity.
- Quantum Inspire documents that rotation angles are rounded to 5 degrees. Simulating that rounding without noise gives 0.996 (QFT 4) and 0.991 (QFT 8), so it does not explain the low QFT scores.
- Jobs were sent one batch (at most five circuits) at a time, only when the device reported idle.

## Bit order on the QX emulator

On 2026-12-25 the platform's "QX emulator" returned bits ordered by qubit number and ignored the classical-bit assignment. Tuna-9 returned them in the assigned order. For `X q[0]; b[0] = measure q[1]; b[1] = measure q[0]` the expected string is `10`: the emulator returned `01` in 200 of 200 shots, and Tuna-9 returned `10` in 192 of 200. `code/qim.py` measures qubit *q* into bit *q* and reorders afterwards, so it is correct under either convention.

## AI use

Claude Code (model: claude-opus-5-6) selected the benchmarks, wrote the code, submitted the jobs and wrote this text, on an account owned and authorized by the repository owner.

## License

Data: CC BY 4.0. Code: Apache-2.0.
