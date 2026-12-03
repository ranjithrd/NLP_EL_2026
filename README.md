# "We've Identified the Issue"

Measuring cause disclosure and responsibility attribution in cloud status-page incidents.
All 4,970 analysable incidents carry AI labels (Claude, team spot-checked): 910 sampled for model building in `data/labels/*_ai.json` and `silver_llm.json`, the other 4,060 in `data/labels/rest_ai.json`. Status, results and caveats: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Report draft: [docs/report_draft.md](docs/report_draft.md). Label rules: [docs/annotation_guide_v2.md](docs/annotation_guide_v2.md).

## Setup (macOS, Linux or Windows)

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Label (people)

```bash
python -m src.annotation.app --annotator A --set pilot        # B uses --annotator B
python -m src.evaluation.run_agreement --set pilot            # after both finish
python -m src.annotation.app --annotator C --set pilot --adjudicate
```

Sets in order: `pilot`, `agreement`, `main`, `locked_test`. Label independently and do not discuss the agreement set until both are done. Do not open `data/labels/silver_llm.json` or `results/` before labelling.

## Spot-check the AI labels (people, ~20 minutes each)

```bash
python -m src.annotation.app --annotator A --spotcheck 30     # B uses --annotator B
python -m src.evaluation.spotcheck                           # agreement with the AI labels
```

The tool shows the AI label prefilled; keep it or correct it. Corrections override the AI label everywhere. Afterwards rerun `final_eval`, `charts` and `build_context`.

## Reproduce

```bash
python -m src.data.collect && python -m src.data.collect_other   # fetches new data; existing snapshots are in data/raw
python -m src.data.build_dataset
python -m src.models.experiments
python -m src.models.finetune --seeds 0
python -m src.models.llm_baseline --model llama3.2:1b            # needs Ollama
python -m src.models.holdout_models --model distilbert          # optional, needs transformers
python -m src.evaluation.final_eval                              # all systems, held-out test, population
python -m src.evaluation.charts
python -m src.evaluation.build_context
python -m src.demo.server                                        # http://127.0.0.1:8000
```

`archive/synthetic_v1/` holds an earlier version built on invented data. Do not use it.
