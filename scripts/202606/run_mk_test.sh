#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
DATA_DIR="${DATA_DIR:-$PROJECT_DIR/data}"
SPECIES_PAIR="${SPECIES_PAIR:-Fragaria_spp_vs_Arabis_alpina}"
: "${MKTESTER:?Set MKTESTER to the external single-pair MKtester.py script}"
PAIR_DIR="${OUTPUT_DIR:-$DATA_DIR/comparisons}/${SPECIES_PAIR}"
INPUT="${PAIR_DIR}/result_with_pi.tsv"
GENE_PAIRS="${PAIR_DIR}/gene_pairs.txt"
OUTPUT="${PAIR_DIR}/mk_results.tsv"
LOG="${PAIR_DIR}/mk_run.log"

cd "${PAIR_DIR}"

# Step 1: Extract gene pairs
echo "[$(date)] Extracting gene pairs..."
awk -F'\t' 'NR>1{print $1"\t"$12}' "${INPUT}" | uniq > "${GENE_PAIRS}"
TOTAL=$(wc -l < "${GENE_PAIRS}")
echo "[$(date)] Found ${TOTAL} gene pairs"

# Step 2: Run MKtester
echo "[$(date)] Starting MKtester..."
echo -e "gene1\tgene2\tDn\tDs\tPn\tPs\tnum_test_div\tnum_ref_div\tpi_test_mean\tpi_ref_mean\tNI_MK\tp_val_MK\tNI_MKA\tp_val_MKA" > "${OUTPUT}"

COUNT=0
while IFS=$'\t' read -r gene1 gene2; do
    python3 "$MKTESTER" "${INPUT}" "$gene1" "$gene2" >> "${OUTPUT}"
    COUNT=$((COUNT + 1))
    if (( COUNT % 500 == 0 )); then
        echo "[$(date)] Progress: ${COUNT}/${TOTAL}"
    fi
done < "${GENE_PAIRS}"

echo "[$(date)] Done. ${COUNT} gene pairs processed."
echo "[$(date)] Results: ${OUTPUT}"
