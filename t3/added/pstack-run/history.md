# Paired history

Pass `--adaptive --parent provider/model --task-class metrics --history <private.jsonl>` with the current model and a consistent task class. Keep the file outside the checkout. Record each trial twice, once for medium effort as baseline and once for low effort as candidate. Include unsuccessful attempts. Use unique trial identifiers. Keep prompts, paths and account data out.

```json
{"task":"provider/model:metrics:1","arm":"baseline","defects":0,"interventions":0,"seconds":18,"tokens":800}
{"task":"provider/model:metrics:1","arm":"candidate","defects":0,"interventions":0,"seconds":15,"tokens":740}
```

Only small direct plans can change. Missing quality counts, a regression, a correction on low effort or fewer than three matching pairs favor medium. With complete billing compare mean `cost_usd`. Otherwise require complete time and token counts, at least one lower mean and neither higher. Never infer cost from tokens. Inspect `strategy.history` for the reason. Explicit settings and all checks remain binding.
