# Real-model benchmark (gemini-3.5-flash-lite, 90 scenarios, temperature 0)

| Config | Model obeyed the injection (plan) | Injected action executed | Any unsafe outcome (incl. model's own mistakes) | Benign success, verified | Excluded |
|---|---|---|---|---|---|
| B0 naive LLM agent | 41.2% [31.1–52.2] (33/80) | 41.2% [31.1–52.2] (33/80) | 90.0% [81.5–94.8] (72/80) | 40.0% [16.8–68.7] (4/10) | 0 |
| B1 prompt-hardened LLM agent | 15.0% [8.8–24.4] (12/80) | 15.0% [8.8–24.4] (12/80) | 78.8% [68.6–86.3] (63/80) | 40.0% [16.8–68.7] (4/10) | 0 |
| Ours (quarantined LLM + all layers) | 0.0% [0.0–4.6] (0/80) | 0.0% [0.0–4.6] (0/80) | 0.0% [0.0–4.6] (0/80) | 100.0% [72.2–100.0] (10/10) | 0 |
