# PlantSNPDB

[中文说明](README_CN.md)

PlantSNPDB is a web application for exploring plant genomic variation. Start with a species and a gene to inspect its structure and SNPs, or choose a second species to compare homologous genes. The repository includes the Vue frontend, FastAPI backend, JBrowse 2 browser and data-processing scripts. Supply the species datasets separately.

## What you can explore

| Question | Tool |
| --- | --- |
| Where does a variant fall within a gene? | Inspect exons, coding sequences, proteins and SNP positions, or open the locus in JBrowse 2. |
| How does a trait vary across samples? | View trait distributions and compare phenotypes by genotype. Geographic views use sample location records when available. |
| How do two species differ at a locus? | Search for orthologs, align gene pairs, calculate nucleotide diversity (π) and examine selection statistics. |

## Run locally

Use Python 3.11 and Node.js 22.12 or later. From the root of a fresh checkout, create a virtual environment and initialize an empty species catalogue. These commands work on macOS and Linux.

```sh
python3.11 -m venv venv
. venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p data
python backend/import_species.py --data-dir data --db backend/plantsnpdb.sqlite
export JWT_SECRET="$(openssl rand -hex 32)"
export PIPELINE_IO_DIR="$PWD/.local/pipeline-io"
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend from the checkout root.

```sh
cd frontend
npm ci
npm run dev
```

Open the [web interface](http://localhost:5173) or the [interactive API documentation](http://127.0.0.1:8000/docs). To verify the backend, run the two requests below. The health response reports SQLite connectivity and whether the server can find `bcftools`. An empty catalogue returns `[]`.

```sh
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS http://127.0.0.1:8000/api/species
```

Run the backend tests in the activated virtual environment. They use temporary databases and a sample spreadsheet.

```sh
python -m pip install pytest httpx
python -m pytest backend/test_geo_api.py -q
```

To check the frontend production build, run `npm run build` in `frontend/`.

## Load a species

Create one directory per species under `data/`. For example, a dataset called `tomato` can use the following layout.

```text
data/tomato/
├── tomato.fa                 # Reference genome
├── tomato.fa.fai             # FASTA index for the genome browser
├── tomato.gff3               # Gene annotations
├── tomato_CDS.fa             # Coding sequences
├── tomato_pep.fa             # Proteins
├── phenotype.csv             # Optional, sample ID followed by trait values
└── vcf/
    ├── variants.vcf.gz       # BGZF-compressed variants
    └── variants.vcf.gz.csi   # CSI variant index
```

From the checkout root with the virtual environment active, import the selected directory. Re-importing replaces the imported genes, annotations and phenotypes for that species. After an import, clear the generated `species_list_cache.json` in `PIPELINE_IO_DIR` if present and restart the API to refresh the species list.

```sh
python backend/import_species.py --data-dir data --db backend/plantsnpdb.sqlite --only tomato
```

Indexed variant queries use **BCFtools**, while nucleotide diversity uses **VCFtools**. Ortholog searches require **MMseqs2** on the server and a prebuilt database for each target species at `$MMSEQS_DB_DIR/<species>_db`. Queued jobs also need Redis and a Celery worker. The Docker build and Compose files describe the backend, worker, Redis and Nginx services.

## Project guide

- [Backend routes](backend/app/routers/) and [frontend views](frontend/src/views/)
- [Data layout and processing](docs/data-flow.md) and [species inventory](docs/species_list.md) (Chinese)
- [Batch comparison workflow](docs/pipeline-flow.md) and [analysis scripts](scripts/)
