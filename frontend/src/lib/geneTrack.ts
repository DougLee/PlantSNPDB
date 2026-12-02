/**
 * Gene structure track rendering — shared by SnpExplorer.drawTrack and
 * SpeciesComparison.drawComparisonTrack (slice #15 D3 抽离).
 *
 * Public part: merge CDS+UTR into blocks, draw CDS/UTR/introns/extension
 * lines. SNP markers differ too much between the two callers (cluster+hover
 * vs cap+dots), so they stay in each component.
 */
import * as d3 from 'd3'

export interface TrackFeature {
  type: string
  start: number
  end: number
}
export interface TrackSnp {
  pos: number
  ref?: string
  alt?: string
  id?: string
}

/** Merge CDS + UTR into contiguous blocks (for intron line drawing). */
export function mergeBlocks(features: TrackFeature[]): { start: number; end: number }[] {
  const cdss = features.filter(f => f.type === 'CDS').sort((a, b) => a.start - b.start)
  const utrs = features.filter(f => f.type.includes('UTR')).sort((a, b) => a.start - b.start)
  const all = [...cdss, ...utrs]
    .map(f => ({ start: f.start, end: f.end }))
    .sort((a, b) => a.start - b.start)
  const blocks: { start: number; end: number }[] = []
  all.forEach(f => {
    if (blocks.length === 0 || f.start > blocks[blocks.length - 1].end) {
      blocks.push({ start: f.start, end: f.end })
    } else {
      blocks[blocks.length - 1].end = Math.max(blocks[blocks.length - 1].end, f.end)
    }
  })
  return blocks
}

/**
 * Draw gene structure: CDS (dark) + UTR (gray) + intron lines + extension
 * lines for isolated SNPs outside the structure.
 *
 * relFn converts absolute genomic pos → plot coordinate (identity for
 * SnpExplorer's absolute scale; relative-from-gene-start for SpeciesComparison).
 *
 * onCds optional callback per CDS rect (e.g. SnpExplorer binds hover tooltip;
 * SpeciesComparison omits it).
 */
export function drawGeneStructure(
  svg: any,
  opts: {
    features: TrackFeature[]
    snps: TrackSnp[]
    x: d3.ScaleLinear<number, number>
    y: number
    trackHeight: number
    relFn: (p: number) => number
    onCds?: (rect: any, f: TrackFeature) => void
  }
): { blocks: { start: number; end: number }[]; cdss: TrackFeature[]; utrs: TrackFeature[] } {
  const { features, snps, x, y, trackHeight, relFn, onCds } = opts
  const cdss = features.filter(f => f.type === 'CDS').sort((a, b) => a.start - b.start)
  const utrs = features.filter(f => f.type.includes('UTR')).sort((a, b) => a.start - b.start)
  const blocks = mergeBlocks(features)

  // CDS (dark)
  cdss.forEach(f => {
    const rect = svg.append('rect')
      .attr('x', x(relFn(f.start)))
      .attr('y', y - trackHeight / 2)
      .attr('width', Math.max(2, x(relFn(f.end)) - x(relFn(f.start))))
      .attr('height', trackHeight)
      .attr('fill', '#1e293b')
      .attr('rx', 1)
    onCds?.(rect, f)
  })

  // UTR (gray)
  utrs.forEach(f => {
    svg.append('rect')
      .attr('x', x(relFn(f.start)))
      .attr('y', y - trackHeight / 2)
      .attr('width', Math.max(2, x(relFn(f.end)) - x(relFn(f.start))))
      .attr('height', trackHeight)
      .attr('fill', '#94a3b8')
      .attr('rx', 1)
  })

  // Intron lines between contiguous blocks
  for (let i = 0; i < blocks.length - 1; i++) {
    svg.append('line')
      .attr('x1', x(relFn(blocks[i].end)))
      .attr('x2', x(relFn(blocks[i + 1].start)))
      .attr('y1', y).attr('y2', y)
      .attr('stroke', '#64748b').attr('stroke-width', 1.5)
  }

  // Extension lines for SNPs outside the gene structure (thick gray, ~2Kb)
  if (blocks.length > 0) {
    const firstStart = blocks[0].start
    const lastEnd = blocks[blocks.length - 1].end
    if (snps.some(s => s.pos < firstStart)) {
      svg.append('line')
        .attr('x1', x(relFn(firstStart - 2000))).attr('x2', x(relFn(firstStart)))
        .attr('y1', y).attr('y2', y)
        .attr('stroke', '#94a3b8').attr('stroke-width', 4)
    }
    if (snps.some(s => s.pos > lastEnd)) {
      svg.append('line')
        .attr('x1', x(relFn(lastEnd))).attr('x2', x(relFn(lastEnd + 2000)))
        .attr('y1', y).attr('y2', y)
        .attr('stroke', '#94a3b8').attr('stroke-width', 4)
    }
  }

  return { blocks, cdss, utrs }
}
