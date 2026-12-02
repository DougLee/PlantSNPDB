#!/usr/bin/env Rscript


# --- Library Loading with Error Handling ---
suppressPackageStartupMessages({
  if (!require("ggplot2")) stop("Error: R package 'ggplot2' is required.")
  if (!require("optparse")) stop("Error: R package 'optparse' is required.")
  if (!require("grid")) stop("Error: R package 'grid' is required.")
  if (!require("ggrepel")) stop("Error: R package 'ggrepel' is required.")
})

# --- Argument Parsing ---
option_list <- list(
  make_option(c("-g", "--gff"), type="character", default=NULL, 
              help="Path to GFF annotation file (Required)", metavar="file"),
  make_option(c("-i", "--input"), type="character", default=NULL, 
              help="Path to SNP input file (HapMap format) (Required)", metavar="file"),
  make_option(c("-u", "--up"), type="integer", default=2000, 
              help="Upstream extension in bp [default= %default]", metavar="number"),
  make_option(c("-d", "--down"), type="integer", default=2000, 
              help="Downstream extension in bp [default= %default]", metavar="number"),
  make_option(c("-o", "--output"), type="character", default="snp_gene_plot.pdf", 
              help="Output PDF filename [default= %default]", metavar="file"),
  make_option(c("-w", "--width"), type="double", default=10, 
              help="Plot width in inches [default= %default]", metavar="number"),
  make_option(c("-H", "--height"), type="double", default=6, 
              help="Plot height in inches [default= %default]", metavar="number")
)

opt_parser <- OptionParser(option_list=option_list)
opt <- parse_args(opt_parser)

# --- Validation ---
if (is.null(opt$gff) || is.null(opt$input)) {
  print_help(opt_parser)
  stop("Error: Both --gff and --input arguments are required.", call.=FALSE)
}

if (!file.exists(opt$gff)) stop(paste("Error: GFF file not found:", opt$gff), call.=FALSE)
if (!file.exists(opt$input)) stop(paste("Error: SNP file not found:", opt$input), call.=FALSE)

message("----------------------------------------------------------------")
message("Starting SNP and Gene Visualization")
message("----------------------------------------------------------------")
message(sprintf("GFF File   : %s", opt$gff))
message(sprintf("SNP File   : %s", opt$input))
message(sprintf("Upstream   : %d bp", opt$up))
message(sprintf("Downstream : %d bp", opt$down))
message("----------------------------------------------------------------")

# --- Data Parsing Functions ---

parse_gff <- function(gff_file) {
  message("Parsing Annotation file...")
  
  # Check extension to decide if BED or GFF
  if (grepl("\\.bed$", gff_file, ignore.case = TRUE)) {
    message("Detected BED format.")
    bed <- read.table(gff_file, sep="\t", stringsAsFactors=FALSE, header=FALSE, fill=TRUE)
    # Standard BED: chrom, start, end, name, score, strand
    # User BED: A07 92919669 92922756 Ghir_A07_G02488 gene . -
    
    if (ncol(bed) < 3) stop("Error: BED file must have at least 3 columns.")
    
    res <- bed[, 1:3]
    colnames(res) <- c("chrom", "start", "end")
    
    if (ncol(bed) >= 4) {
      # Extract type from the 4th column (e.g., "Ghir_A07_G02488 exon")
      # We assume the type is the last word in the string
      res$type <- sapply(strsplit(as.character(bed[, 4]), " "), function(x) tail(x, 1))
      
      # Handle special mapping if needed (e.g. three_prime_UTR -> three_prime_UTR)
      # The user's file seems to have standard terms like CDS, exon, five_prime_UTR
    } else {
      res$type <- "region"
    }
    
    return(res)
  }

  # Fallback to GFF parsing
  message("Assuming GFF format.")
  # Read GFF (skip comments)
  # Try tab-separated first (Standard GFF)
  gff <- tryCatch({
    read.table(gff_file, sep="\t", comment.char="#", quote="", stringsAsFactors=FALSE, header=FALSE)
  }, error = function(e) { NULL })
  
  # Check if it parsed correctly (needs at least 9 columns)
  if (is.null(gff) || ncol(gff) < 9) {
    message("Warning: GFF appears not to be tab-separated or has fewer columns. Attempting whitespace separation...")
    gff <- read.table(gff_file, sep="", comment.char="#", quote="", stringsAsFactors=FALSE, header=FALSE, fill=TRUE)
  }
  
  if (ncol(gff) < 9) {
    stop("Error: GFF file has fewer than 9 columns even after trying whitespace separation.")
  }
  
  # If more than 9 columns, merge 9:end into 9 (attributes)
  if (ncol(gff) > 9) {
    # Combine columns 9 to end
    gff[, 9] <- apply(gff[, 9:ncol(gff)], 1, paste, collapse=" ")
    gff <- gff[, 1:9]
  }
  
  colnames(gff) <- c("chrom", "source", "type", "start", "end", "score", "strand", "phase", "attributes")
  
  return(gff)
}

parse_snps <- function(snp_file) {
  message("Parsing SNP file...")
  
  # Detect separator
  first_line <- readLines(snp_file, n=1)
  if (grepl(",", first_line)) {
    sep_char <- ","
    message("Detected comma-separated SNP file.")
  } else {
    sep_char <- "\t"
    message("Detected tab-separated SNP file.")
  }
  
  snps <- read.table(snp_file, header=TRUE, sep=sep_char, comment.char="", stringsAsFactors=FALSE, check.names=FALSE)
  
  # Normalize column names to upper case for checking
  cols_upper <- toupper(colnames(snps))
  
  # Initialize result dataframe
  snp_data <- NULL
  
  # Case 1: New format (CHR, POS, REF, ALT)
  if ("CHR" %in% cols_upper && "POS" %in% cols_upper) {
    # Map back to original indices
    chr_idx <- which(cols_upper == "CHR")[1]
    pos_idx <- which(cols_upper == "POS")[1]
    
    snp_data <- data.frame(chrom = snps[, chr_idx], pos = as.numeric(snps[, pos_idx]), stringsAsFactors = FALSE)
    
    if ("REF" %in% cols_upper && "ALT" %in% cols_upper) {
      ref_idx <- which(cols_upper == "REF")[1]
      alt_idx <- which(cols_upper == "ALT")[1]
      snp_data$alleles <- paste(snps[, ref_idx], snps[, alt_idx], sep="/")
    } else {
      snp_data$alleles <- "N/N"
    }
  } 
  # Case 2: Standard HapMap (chrom, pos, alleles/rs#) - Checking loosely
  else if (sum(c("CHROM", "POS") %in% cols_upper) == 2) {
    chr_idx <- which(cols_upper == "CHROM")[1]
    pos_idx <- which(cols_upper == "POS")[1]
    
    snp_data <- data.frame(chrom = snps[, chr_idx], pos = as.numeric(snps[, pos_idx]), stringsAsFactors = FALSE)
    
    if ("ALLELES" %in% cols_upper) {
      all_idx <- which(cols_upper == "ALLELES")[1]
      snp_data$alleles <- snps[, all_idx]
    } else {
      snp_data$alleles <- "N/N"
    }
  }
  # Case 3: Fallback by index (2=alleles, 3=chrom, 4=pos)
  else {
    message("Warning: Could not identify columns by name. Assuming HapMap columns (2=alleles, 3=chrom, 4=pos).")
    if(ncol(snps) < 4) stop("Error: SNP file has fewer than 4 columns.")
    snp_data <- data.frame(
      alleles = snps[, 2],
      chrom = snps[, 3],
      pos = as.numeric(snps[, 4]),
      stringsAsFactors = FALSE
    )
  }
  
  # Create label
  snp_data$label <- paste0(snp_data$pos, "(", snp_data$alleles, ")")
  
  return(snp_data)
}

extract_attribute <- function(attr_string, key) {
  # Extract value from key=value; string
  pattern <- paste0(key, "=([^;]+)")
  match <- regexec(pattern, attr_string)
  regmatches(attr_string, match)[[1]][2]
}

# --- Plotting Function ---

create_gene_snp_plot <- function(mrna, exons, cds, utrs, snps, plot_start, plot_end, chrom) {
  # Define Y-axis positions
  y_gene <- 1
  y_snp_marker <- 2
  
  # Colors (Modern Scientific Palette)
  col_genome_axis <- "grey40" # Darker grey for the main axis
  col_exon   <- "#2F4F4F"    # Dark Slate Grey (Exon) - Swapped with CDS
  col_utr    <- "#E7B800"    # Golden Yellow (UTR) - Balanced with Teal and Dark Grey
  col_cds    <- "#86BCB6"    # Soft Teal (CDS) - Swapped with Exon
  col_snp    <- "#E64B35"    # Nature Red
  
  # Create base plot
  p <- ggplot() +
    theme_classic(base_size = 16) +
    theme(
      axis.line.y = element_blank(),
      axis.text.y = element_blank(),
      axis.ticks.y = element_blank(),
      axis.title.y = element_blank(),
      panel.grid.major = element_blank(),
      panel.grid.minor = element_blank(),
      plot.title = element_text(hjust = 0.5, face = "bold", size = 18, margin = margin(b = 10)),
      plot.subtitle = element_text(hjust = 0.5, color = "grey40", size = 14, margin = margin(b = 20)),
      legend.position = "bottom",
      axis.line.x = element_line(color = "grey30", linewidth = 0.8),
      plot.margin = margin(t = 20, r = 20, b = 20, l = 20, unit = "pt") # Add margins to prevent cutting
    ) +
    scale_x_continuous(labels = scales::comma, expand = c(0, 0)) + # Tight fit to plot_start/end
    labs(
      title = paste("Gene Structure & SNP Landscape"),
      subtitle = sprintf("Chromosome %s | %s - %s", chrom, scales::comma(plot_start), scales::comma(plot_end)),
      x = "Genomic Position (bp)"
    )
  
  # 1. Gene Structure Track
  
  # Genome Axis Line (Spanning the entire plot region)
  p <- p + annotate("segment", x = plot_start, xend = plot_end, y = y_gene, yend = y_gene, 
                    color = col_genome_axis, linewidth = 1)
  
  # CDS (Main coding region, thickest - drawn first as requested)
  if (nrow(cds) > 0) {
    p <- p + geom_rect(
      data = cds,
      aes(xmin = start, xmax = end, ymin = y_gene - 0.2, ymax = y_gene + 0.2, fill = "CDS"),
      color = NA, alpha = 0.8
    )
  }

  # Exons (Base layer)
  if (nrow(exons) > 0) {
    p <- p + geom_rect(
      data = exons,
      aes(xmin = start, xmax = end, ymin = y_gene - 0.12, ymax = y_gene + 0.12, fill = "Exon"),
      color = NA, alpha = 0.6
    )
  }
  
  # UTRs (Layer on top of Exons if present, thinner to not hide exon boundaries)
  if (!is.null(utrs) && nrow(utrs) > 0) {
    p <- p + geom_rect(
      data = utrs,
      aes(xmin = start, xmax = end, ymin = y_gene - 0.06, ymax = y_gene + 0.06, fill = "UTR"),
      color = NA, alpha = 0.9
    )
  }
  
  # 2. SNP Track
  if (nrow(snps) > 0) {
    # Vertical Guide Lines (Dashed)
    # Start exactly from y_gene to connect to the axis
    p <- p + geom_segment(
      data = snps,
      aes(x = pos, xend = pos, y = y_gene, yend = y_snp_marker),
      color = "grey60", linetype = "dotted", linewidth = 0.6
    )
    
    # SNP Markers (Points)
    p <- p + geom_point(
      data = snps,
      aes(x = pos, y = y_snp_marker, color = "SNP"),
      size = 3.5, shape = 21, fill = col_snp, stroke = 1.2
    )
    
    # Smart Labels (Vertical Text)
    # Using geom_text_repel with angle = 90 for vertical alignment
    p <- p + geom_text_repel(
      data = snps,
      aes(x = pos, y = y_snp_marker, label = label),
      angle = 90,          # Vertical text
      nudge_y = 0.5,       # Move up from the point
      direction = "x",     # Move along X to avoid overlap, keeping verticality
      vjust = 0.5,         # Center alignment vertically (relative to rotated text)
      hjust = 0,           # Left alignment (bottom of text) to start near the point
      size = 3.5,
      fontface = "plain",
      color = "grey20",
      min.segment.length = 0.2,
      segment.color = "grey70",
      segment.size = 0.4,
      ylim = c(y_snp_marker + 0.2, NA) # Ensure text starts above the marker
    )
  }
  
  # Custom Legend
  # Define values dynamically based on presence of UTRs
  fill_values <- c("Exon" = col_exon, "CDS" = col_cds)
  if (!is.null(utrs) && nrow(utrs) > 0) {
    fill_values <- c("Exon" = col_exon, "UTR" = col_utr, "CDS" = col_cds)
  }
  
  p <- p + scale_fill_manual(
    name = "Gene Features",
    values = fill_values,
    guide = guide_legend(override.aes = list(alpha = 0.8))
  ) +
  scale_color_manual(
    name = "",
    values = c("SNP" = "white"), 
    labels = c("SNP"),
    guide = guide_legend(override.aes = list(shape = 21, fill = col_snp, color = col_snp, size = 4))
  )
  
  # Adjust Limits
  # Increase Y limit to accommodate vertical text
  p <- p + coord_cartesian(ylim = c(0.5, 5.5), xlim = c(plot_start, plot_end), clip = "off")
  
  return(p)
}

# --- Main Processing ---

# 1. Load Data
gff_data <- parse_gff(opt$gff)
snp_data <- parse_snps(opt$input)

# 2. Determine Gene Region
gene_features <- gff_data[gff_data$type %in% c("gene", "mRNA"), ]
if (nrow(gene_features) == 0) {
  gene_start <- min(gff_data$start)
  gene_end <- max(gff_data$end)
  chrom <- gff_data$chrom[1]
  message("Warning: No 'gene' or 'mRNA' feature found. Using extent of all features.")
} else {
  gene_start <- min(gene_features$start)
  gene_end <- max(gene_features$end)
  chrom <- gene_features$chrom[1]
}

message(sprintf("Gene Region: %s:%d-%d", chrom, gene_start, gene_end))

# 3. Define Plotting Region
plot_start <- gene_start - opt$up
plot_end <- gene_end + opt$down

message(sprintf("Plot Region: %s:%d-%d (Size: %d bp)", chrom, plot_start, plot_end, plot_end - plot_start + 1))

# 4. Filter SNPs
target_snps <- snp_data[snp_data$chrom == chrom & 
                        snp_data$pos >= plot_start & 
                        snp_data$pos <= plot_end, ]

message(sprintf("Found %d SNPs in the plotting region.", nrow(target_snps)))

# 5. Prepare Gene Structure Data
gene_gff <- gff_data[gff_data$chrom == chrom & gff_data$end >= gene_start & gff_data$start <= gene_end, ]
exons <- gene_gff[gene_gff$type == "exon", ]
cds <- gene_gff[gene_gff$type == "CDS", ]
mrna <- gene_gff[gene_gff$type == "mRNA", ]
utrs <- gene_gff[gene_gff$type %in% c("five_prime_UTR", "three_prime_UTR"), ]

if (nrow(mrna) == 0) {
  mrna <- data.frame(start=gene_start, end=gene_end)
}

# --- Generate and Save Plot ---
message("Generating plot...")
p <- create_gene_snp_plot(mrna, exons, cds, utrs, target_snps, plot_start, plot_end, chrom)

message(sprintf("Saving output to %s...", opt$output))
ggsave(filename = opt$output, plot = p, width = opt$width, height = opt$height, dpi = 600, device = "pdf")

message("Done!")
