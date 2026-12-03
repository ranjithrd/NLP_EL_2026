# "We've Identified the Issue"

Measuring cause disclosure and responsibility attribution in cloud status-page incidents.
Status, results and caveats: [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md). Label rules: [docs/annotation_guide_v2.md](docs/annotation_guide_v2.md).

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

## Reproduce

```bash
python -m src.data.collect && python -m src.data.collect_other   # fetches new data; existing snapshots are in data/raw
python -m src.data.build_dataset
python -m src.models.experiments
python -m src.models.finetune --seeds 0
python -m src.models.llm_baseline --model llama3.2:1b            # needs Ollama
python -m src.evaluation.analysis
python -m src.evaluation.build_context
python -m src.demo.server                                        # http://127.0.0.1:8000
```

`archive/synthetic_v1/` holds an earlier version built on invented data. Do not use it.
