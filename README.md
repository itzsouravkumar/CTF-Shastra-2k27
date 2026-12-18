# CTF-Shastra-2k27

Shaastra 2027 CTF - Round 2 writeup and solve scripts.

**Team:** Lesgo  
**Participant:** Sourav Kumar (solo)

## What this repo contains

- `CTF_PROGRESS.md` - main challenge-by-challenge writeup (approach, commands, evidence, code snippets).
- `challenges/` - challenge files, downloads/artifacts, and solver scripts.
- `submission/Lesgo_SouravKumar_Round2_Final_Report.pdf` - final short report (thinking process + evidence).
- `submission/evidence/` - supporting evidence (hashes, logs, live-response captures).

## Solved challenges (this workspace)

| Challenge | Category | Flag |
| --- | --- | --- |
| Git World | misc | `Shaastra{m@ster_!n_g1t_commit}` |
| Time Capsule | crypto | `Shaastra{time.is.not.a.secret.key.2b9f}` |
| Maze_puzzle | misc | `Shaastra{y0u_3sc4p3d_th3_gl4d3_n0w_run_m4z3_runn3r}` |
| ERROR 404! | pwn | `Shaastra{th3_c4k3_w4s_4_l13_but_th3_0v3rfl0w_w4s_r34l}` |
| Php Login | web | `Shaastra{w0w_u_g03_y03r_a45w3r}` |
| Constant Time | crypto | `Shaastra{no.inverse.no.nonlinearity.no.secret.a6d3}` |
| Bananino | misc/rev | `Shaastra{k3y_g3n_m4k3s_m3_d1zzy}` |
| Quorum | crypto | `Shaastra{never.zero.is.never.random.c58e}` |
| Laggy Tetris | web/game | `Shaastra{n3v3r_g0nn4_g1v3_y0u_4n_I_p13c3}` |
| DYnasty | pwn | `Shaastra{th3_n0rth_r3m3mb3rs_3v3ry_r3turn_4ddr3ss}` |
| Aetherion Dynamics | web | `Shaastra{Wh1ch_D3v_L3ft_D3bug_M0d3_F1r3_H1m}` |
| 404 | web | `Shaastra{th353_4r3_n0t_th3_p4g3s_y0u_4r3_l00k1ng_f0r}` |
| Scan Mania | forensics | `Shaastra{Th!s_1s_the_fl@g}` |
| Judgment Day | forensics | `Shaastra{end.of.the.world.secret}` |
| Torsion | crypto/rev | `Shaastra{s3lf_r3wr1t1ng_0pc0d3s}` |

## Solver scripts

- `challenges/Maze_puzzle/solve_maze.py`
- `challenges/ERROR 404!/solve_err.py`
- `challenges/Php Login/solve_phplogin.py`
- `challenges/Constant Time/solve_ctaes.py`
- `challenges/challenge_7_bananino/solve_bananino.py`
- `challenges/Quorum/solve_quorum.py`
- `challenges/LaggyTetris/solve_laggy_tetris.py`
- `challenges/DYnasty_chal/solve_dynasty.py`
- `challenges/Aetherion/solve_aetherion.py`
- `challenges/web404/solve_404.py`

## Notes

- Writeups are in my own words and focused on the actual steps/commands used.
- Some service-based challenges require the original live endpoints to replay.
- Sensitive tokens/credentials are not included.
