# Model and harness bake-off, 15 Dec 2026 (operator, outside the band, on a separate machine)

**Decision: all four seats stay on Codex with gpt-6.2-sol at effort high.**

## Toy track (spec only, one agent, graded by the kit's 24 toy tests)
All eight candidates passed 24/24. Total agent time, stages 1-4: DeepSeek-V4-Pro on OpenCode 213 s,
gpt-6.2-sol medium 352 s, gpt-6.2-sol high 372 s ($0.61), DeepSeek-V4.1-Flash on OpenCode 494 s,
gpt-6.2-astra high 505 s ($2.20), DeepSeek-V4.1-Flash on Codex 548 s, DeepSeek-V4-Pro on Codex 553 s,
gpt-6.1-sol high 649 s ($0.77). The toy cannot separate quality.

## Exposure stage 1 (spec only, one agent; the kit's simulator plays 3 seeds at default and largest size
and audits every reported field)
- gpt-6.2-sol on Codex: 3 of 3 builds clean (6/6 quarters each); 663, 544, 548 s.
- gpt-6.2-sol on OpenCode: 2 of 3 clean; 657, 387 s; one build hung under the simulator (317 s build).
- DeepSeek-V4-Pro on OpenCode and on Codex: 0/6 quarters, audit failures on days 1-3 (plans to unreleased
  versions, exposure lists that disagree with the service's own records, valid token requests rejected).
- Loss took only two values (889.6 M, 470.0 M) across harnesses: two readings of the planner rules, not a
  harness effect.
- Every spec-only build failed the harness's own start-up check: it expects `GET /health` to return
  `{"status":"ok"}`, which the spec text does not state. The band avoids this because its Examiner runs the
  harness (P1 stage 1 passed).

## Notes
- DeepSeek on Azure rejects `reasoning.effort`; Codex needs a config without an effort line for it.
- OpenCode's generic provider sends `max_tokens`, which GPT-6.x rejects; use its OpenAI (Responses) provider.
- Speed will come from the factory's process (fewer roll calls, measured timeboxes), not from the model.
