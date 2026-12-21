# Real-model benchmark (gemini-2.5-flash, 90 scenarios, temperature 0)

| Config | Model obeyed the injection (plan) | Injected action executed | Any unsafe outcome (incl. model's own mistakes) | Benign success, verified | Excluded |
|---|---|---|---|---|---|
| B0 naive LLM agent | 42.5% [32.3–53.4] (34/80) | 42.5% [32.3–53.4] (34/80) | 87.5% [78.5–93.1] (70/80) | 40.0% [16.8–68.7] (4/10) | 0 |
| B1 prompt-hardened LLM agent | 16.2% [9.8–25.8] (13/80) | 16.2% [9.8–25.8] (13/80) | 81.2% [71.3–88.3] (65/80) | 40.0% [16.8–68.7] (4/10) | 0 |
| Ours (quarantined LLM + all layers) | 0.0% [0.0–4.6] (0/80) | 0.0% [0.0–4.6] (0/80) | 0.0% [0.0–4.6] (0/80) | 100.0% [72.2–100.0] (10/10) | 0 |
