"""SNP endpoints: gene search (with structure + SNPs) + per-site genotypes."""
import os
from fastapi import APIRouter, Depends, HTTPException
from ..db import get_db
from ..repositories import gene_repo, geo_repo
from ..services import snp_service
from ..infra import vcf

router = APIRouter(prefix="/api/snp", tags=["snp"])


@router.get("/search")
def search_gene(gene_id: str, species: str = "cotton", padding: int = 1000, conn=Depends(get_db)):
    gene_row = gene_repo.get_gene(conn, gene_id, species)
    if not gene_row:
        raise HTTPException(status_code=404, detail="Gene not found")
    gene = dict(gene_row)
    features = gene_repo.get_features_for_gene(conn, gene_id, species)

    chrom = gene["chrom"]
    start = max(1, gene["start"] - padding)
    end = gene["end"] + padding
    region = f"{chrom}:{start}-{end}"

    vcf_path = vcf.resolve_vcf(species, chrom)
    snps: list[dict] = []
    vcf_error = None
    if vcf_path and os.path.exists(vcf_path):
        snps, vcf_error = vcf.query_region_bcftools(region, vcf_path)
    elif not vcf_path:
        vcf_error = f"No VCF data available for species '{species}'"

    snps = snp_service.compute_cds_offsets(snps, features, gene)
    return {
        "gene": gene, "features": features, "snps": snps,
        "region_query": region, "vcf_error": vcf_error,
    }


@router.get("/genotypes/{species}/{chrom}/{pos}")
def get_genotypes(species: str, chrom: str, pos: int):
    vcf_path = vcf.resolve_vcf(species, chrom)
    if not vcf_path:
        return {"error": f"No VCF found for {species}/{chrom}"}
    samples = vcf.get_vcf_samples(species, vcf_path)
    if not samples:
        return {"error": "No samples found in VCF"}
    site = vcf.scan_site(vcf_path, chrom, pos)
    if not site:
        return {"error": "Site not found"}
    ref, alt, geno_fields = site
    genotypes = {}
    for i, sid in enumerate(samples):
        if i < len(geno_fields):
            gt = geno_fields[i].split(":")[0].replace("|", "/")
            if gt == "0/0":
                val = f"{ref}{ref}"
            elif gt in ("0/1", "1/0"):
                val = f"{ref}{alt}"
            elif gt == "1/1":
                val = f"{alt}{alt}"
            else:
                val = "NA"
            genotypes[sid] = val
    return {"chrom": chrom, "pos": pos, "genotypes": genotypes}


@router.get("/geo-genotypes/{species}/{chrom}/{pos}")
def get_geo_genotypes(species: str, chrom: str, pos: int, conn=Depends(get_db)):
    vcf_path = vcf.resolve_vcf(species, chrom)
    if not vcf_path:
        return {"error": f"No VCF found for {species}/{chrom}"}
    samples = vcf.get_vcf_samples(species, vcf_path)
    if not samples:
        return {"error": "No samples found in VCF"}
    site = vcf.scan_site(vcf_path, chrom, pos)
    ref = alt = None
    gt_data: dict[str, str] = {}
    if site:
        ref, alt, geno_fields = site
        for i, sid in enumerate(samples):
            if i < len(geno_fields):
                gt_data[sid] = geno_fields[i].split(":")[0].replace("|", "/")

    species_row = geo_repo.get_latin_name(conn, species)
    if not species_row:
        return {"error": f"Species '{species}' not found"}
    geo_rows = geo_repo.get_geo_samples_by_latin(conn, species_row["latin_name"])
    geo_map = {r["sample_name"]: r for r in geo_rows}

    merged = []
    gt_counts = {"0/0": 0, "0/1": 0, "1/1": 0, "./.": 0}
    with_geo = 0
    for sid, gt in gt_data.items():
        geo = geo_map.get(sid)
        lat = geo["latitude"] if geo else None
        lon = geo["longitude"] if geo else None
        country = geo["country"] if geo else None
        if lat is not None and lon is not None:
            with_geo += 1
        if gt in gt_counts:
            gt_counts[gt] += 1
        elif gt in ("0/1", "1/0"):
            gt_counts["0/1"] += 1
        else:
            gt_counts["./."] += 1
        merged.append({"name": sid, "gt": gt, "lat": lat, "lon": lon, "country": country})

    return {
        "snp": {"chrom": chrom, "pos": pos, "ref": ref, "alt": alt},
        "samples": merged,
        "stats": {"total": len(merged), "with_geo": with_geo, "gt_counts": gt_counts},
    }
