/**
 * Shared Gene Structure Comparison renderer for NucleotideDiversity.vue and
 * SpeciesComparison.vue.
 *
 * Uses global 1D isotonic regression (Pool Adjacent Violators Algorithm) to
 * resolve SNP label collisions without crossing leader lines, aligns labels on
 * a uniform baseline with three-segment elbow leaders, and measures actual
 * label bounding boxes to dynamically size top padding and bottom axis/legend
 * placement.
 */
import * as d3 from 'd3'
import { drawGeneStructure, type TrackFeature, type TrackSnp } from './geneTrack'

export interface ComparisonGeneInput {
  gene: { id: string; start: number; end: number }
  features: TrackFeature[]
  snps: TrackSnp[]
}

export interface ComparisonTrackOptions {
  container: HTMLElement
  tooltipSelector: string
  geneA: ComparisonGeneInput
  geneB: ComparisonGeneInput
  speciesA: string
  speciesB: string
  /** Prefer SNPs inside CDS intervals when sampling down to maxLabeled. */
  preferCdsSnps?: boolean
  maxLabeled?: number
}

/**
 * Global 1D order-preserving collision resolver (PAVA).
 * Minimizes sum((out[i] - xs[i])^2) subject to:
 *   out[i + 1] - out[i] >= minGap
 *   minX <= out[i] <= maxX
 */
export function resolveLabelPositions(
  xs: number[],
  minGap: number,
  minX: number,
  maxX: number
): number[] {
  const n = xs.length
  if (n === 0) return []
  if (n === 1) return [Math.min(maxX, Math.max(minX, xs[0]))]

  const span = Math.max(0, maxX - minX)
  const gap = (n - 1) * minGap <= span ? minGap : span / (n - 1)

  // Pool Adjacent Violators on shifted coordinates z[i] = x[i] - i * gap
  const blocks: { sum: number; count: number }[] = []
  for (let i = 0; i < n; i++) {
    blocks.push({ sum: xs[i] - i * gap, count: 1 })
    while (blocks.length >= 2) {
      const curr = blocks[blocks.length - 1]
      const prev = blocks[blocks.length - 2]
      if (prev.sum / prev.count > curr.sum / curr.count) {
        prev.sum += curr.sum
        prev.count += curr.count
        blocks.pop()
      } else {
        break
      }
    }
  }

  const out: number[] = new Array(n)
  let idx = 0
  for (const b of blocks) {
    const mean = b.sum / b.count
    for (let k = 0; k < b.count; k++) {
      out[idx] = mean + idx * gap
      idx++
    }
  }

  // Clamp within [minX, maxX] while strictly preserving minimum spacing
  if (out[0] < minX) {
    out[0] = minX
    for (let i = 1; i < n; i++) {
      out[i] = Math.max(out[i], out[i - 1] + gap)
    }
  }
  if (out[n - 1] > maxX) {
    out[n - 1] = maxX
    for (let i = n - 2; i >= 0; i--) {
      out[i] = Math.min(out[i], out[i + 1] - gap)
    }
  }

  return out
}

function pickEven<T>(arr: T[], n: number, sortKey: (item: T) => number): T[] {
  if (n <= 0 || arr.length === 0) return []
  const sorted = arr.slice().sort((a, b) => sortKey(a) - sortKey(b))
  if (sorted.length <= n) return sorted
  const step = Math.ceil(sorted.length / n)
  return sorted.filter((_, i) => i % step === 0)
}

export function renderComparisonTrack(opts: ComparisonTrackOptions): void {
  const {
    container,
    tooltipSelector,
    geneA,
    geneB,
    speciesA,
    speciesB,
    preferCdsSnps = false,
    maxLabeled = 15,
  } = opts

  container.innerHTML = ''

  const width = Math.max(container.clientWidth || 800, 560)
  const initialHeight = 460
  const margin = { top: 20, right: 40, bottom: 50, left: 220 }
  const svg = d3.select(container).append('svg')
    .attr('width', width)
    .attr('height', initialHeight)
    .attr('viewBox', `0 0 ${width} ${initialHeight}`)

  const lenA = geneA.gene.end - geneA.gene.start
  const lenB = geneB.gene.end - geneB.gene.start
  const maxLen = Math.max(lenA, lenB)
  const pad = maxLen * 0.05 || 500

  const x = d3.scaleLinear()
    .domain([0, maxLen + pad])
    .range([margin.left, width - margin.right])

  const relA = (absPos: number) => absPos - geneA.gene.start
  const relB = (absPos: number) => absPos - geneB.gene.start

  const trackHeight = 22
  const rowGap = 70
  const rowAY = 160
  const rowBY = rowAY + rowGap
  const tooltip = d3.select(tooltipSelector)

  // Wrap both rows and connecting lines so we can shift downward if top labels overflow y < 16
  const plotGroup = svg.append('g')

  const drawGeneRow = (
    gData: ComparisonGeneInput,
    y: number,
    label: string,
    speciesLabel: string,
    direction: 'above' | 'below',
    relFn: (p: number) => number,
    geneLen: number
  ) => {
    const sign = direction === 'above' ? -1 : 1
    const trackTop = y - trackHeight / 2
    const trackBottom = y + trackHeight / 2
    const trackEdge = direction === 'above' ? trackTop : trackBottom

    drawGeneStructure(plotGroup, {
      features: gData.features || [],
      snps: gData.snps || [],
      x,
      y,
      trackHeight,
      relFn,
    })

    // Gene ID label
    plotGroup.append('text')
      .attr('x', margin.left - 12)
      .attr('y', y + 5)
      .attr('text-anchor', 'end')
      .attr('font-size', '12px')
      .attr('font-weight', '700')
      .attr('font-style', 'italic')
      .attr('fill', '#334155')
      .text(label)

    // Species name subtitle
    plotGroup.append('text')
      .attr('x', margin.left - 12)
      .attr('y', y + 18)
      .attr('text-anchor', 'end')
      .attr('font-size', '9px')
      .attr('font-weight', '600')
      .attr('fill', '#94a3b8')
      .text(speciesLabel)

    const allSnps = (gData.snps || []).filter((s) => {
      const rel = relFn(s.pos)
      return rel >= 0 && rel <= geneLen + pad
    })

    let labeledSnps: TrackSnp[]
    if (preferCdsSnps) {
      const cdsRanges = (gData.features || []).filter((f) => f.type === 'CDS')
      const inCds = (pos: number) => cdsRanges.some((c) => pos >= c.start && pos <= c.end)
      const inCdsSnps = allSnps.filter((s) => inCds(s.pos))
      const outCdsSnps = allSnps.filter((s) => !inCds(s.pos))
      labeledSnps = inCdsSnps.length >= maxLabeled
        ? pickEven(inCdsSnps, maxLabeled, (s) => relFn(s.pos))
        : [...inCdsSnps, ...pickEven(outCdsSnps, maxLabeled - inCdsSnps.length, (s) => relFn(s.pos))]
    } else {
      labeledSnps = pickEven(allSnps, maxLabeled, (s) => relFn(s.pos))
    }

    const snpLayer = plotGroup.append('g')

    // All SNP markers on the gene track edge
    allSnps.forEach((s) => {
      const sx = x(relFn(s.pos))
      if (sx >= margin.left && sx <= width - margin.right) {
        snpLayer.append('circle')
          .attr('cx', sx)
          .attr('cy', trackEdge)
          .attr('r', 2.5)
          .attr('fill', '#e8412e')
          .attr('opacity', 0.45)
      }
    })

    // Visible labeled SNPs sorted left-to-right
    const sorted = labeledSnps
      .map((s) => ({ ...s, sx: x(relFn(s.pos)) }))
      .filter((s) => s.sx >= margin.left && s.sx <= width - margin.right)
      .sort((a, b) => a.sx - b.sx)

    const minLabelGap = 16
    const labelXs = resolveLabelPositions(
      sorted.map((s) => s.sx),
      minLabelGap,
      margin.left + 8,
      width - margin.right - 8
    )

    // Uniform vertical geometry: clean aligned lollipop labels without stair-step clutter
    const dotY = trackEdge + sign * 22
    const leaderEndY = trackEdge + sign * 50
    const elbowBendY = leaderEndY - sign * 8
    const labelTextY = leaderEndY + sign * 4

    sorted.forEach((snp, idx) => {
      const labelX = labelXs[idx]
      const stemPath = Math.abs(labelX - snp.sx) < 0.5
        ? `M${snp.sx},${dotY + sign * 3.5} L${snp.sx},${leaderEndY}`
        : `M${snp.sx},${dotY + sign * 3.5} L${snp.sx},${dotY + sign * 7} L${labelX},${elbowBendY} L${labelX},${leaderEndY}`

      // Vertical connector from gene edge to lollipop dot
      const baseLine = snpLayer.append('line')
        .attr('x1', snp.sx).attr('x2', snp.sx)
        .attr('y1', trackEdge).attr('y2', dotY - sign * 3.5)
        .attr('stroke', '#e8412e')
        .attr('stroke-width', 1)
        .attr('stroke-dasharray', '2,2')
        .attr('opacity', 0.65)

      // Elbow leader line from lollipop dot to label outer end (never enters text)
      const leaderLine = snpLayer.append('path')
        .attr('d', stemPath)
        .attr('fill', 'none')
        .attr('stroke', '#e8412e')
        .attr('stroke-width', 1)
        .attr('stroke-dasharray', '2,2')
        .attr('opacity', 0.65)

      const redDot = snpLayer.append('circle')
        .attr('cx', snp.sx)
        .attr('cy', dotY)
        .attr('r', 3.5)
        .attr('fill', '#e8412e')
        .style('cursor', 'pointer')

      const labelG = snpLayer.append('g')
        .attr('transform', `translate(${labelX}, ${labelTextY}) rotate(-90)`)
        .style('cursor', 'pointer')

      const labelText = labelG.append('text')
        .attr('x', 0)
        .attr('y', 0)
        .attr('dy', '0.32em')
        .attr('text-anchor', direction === 'above' ? 'start' : 'end')
        .attr('font-size', '9.5px')
        .attr('font-weight', '700')
        .attr('fill', '#1e293b')
        .text(`${snp.pos}(${snp.ref ?? '-'}/${snp.alt ?? '-'})`)

      const fullText = `<div class="font-black text-emerald-300 uppercase tracking-widest text-[10px] mb-1">SNP</div>
        <div class="flex justify-between gap-3"><span class="text-slate-400">Position</span><span class="font-bold">${snp.pos}</span></div>
        <div class="flex justify-between gap-3"><span class="text-slate-400">Ref</span><span class="font-bold">${snp.ref ?? '-'}</span></div>
        <div class="flex justify-between gap-3"><span class="text-slate-400">Alt</span><span class="font-bold">${snp.alt ?? '-'}</span></div>
        <div class="flex justify-between gap-3"><span class="text-slate-400">ID</span><span class="font-bold">${snp.id ?? '-'}</span></div>`

      const setHighlight = (on: boolean) => {
        if (on) {
          tooltip.style('display', 'block').html(fullText)
          redDot.attr('r', 5.5).attr('fill', '#b91c1c')
          labelText.attr('fill', '#b91c1c')
          baseLine.attr('stroke', '#b91c1c').attr('stroke-width', 1.6).attr('opacity', 1)
          leaderLine.attr('stroke', '#b91c1c').attr('stroke-width', 1.6).attr('opacity', 1).attr('stroke-dasharray', null)
        } else {
          tooltip.style('display', 'none')
          redDot.attr('r', 3.5).attr('fill', '#e8412e')
          labelText.attr('fill', '#1e293b')
          baseLine.attr('stroke', '#e8412e').attr('stroke-width', 1).attr('opacity', 0.65)
          leaderLine.attr('stroke', '#e8412e').attr('stroke-width', 1).attr('opacity', 0.65).attr('stroke-dasharray', '2,2')
        }
      }

      const bindHover = (sel: any) => {
        sel
          .on('mouseover', () => setHighlight(true))
          .on('mousemove', (e: MouseEvent) => {
            tooltip.style('left', (e.clientX + 14) + 'px').style('top', (e.clientY - 30) + 'px')
          })
          .on('mouseout', () => setHighlight(false))
      }

      bindHover(labelG)
      bindHover(redDot)
    })

    return snpLayer
  }

  const layerA = drawGeneRow(geneA, rowAY, geneA.gene.id, speciesA, 'above', relA, lenA)
  const layerB = drawGeneRow(geneB, rowBY, geneB.gene.id, speciesB, 'below', relB, lenB)

  // Homologous CDS connecting lines
  const cdsA = geneA.features.filter((f) => f.type === 'CDS').sort((a, b) => a.start - b.start)
  const cdsB = geneB.features.filter((f) => f.type === 'CDS').sort((a, b) => a.start - b.start)
  const uniqueCdsA: TrackFeature[] = []
  const seenA = new Set<string>()
  cdsA.forEach((c) => { const k = c.start + '-' + c.end; if (!seenA.has(k)) { seenA.add(k); uniqueCdsA.push(c) } })
  const uniqueCdsB: TrackFeature[] = []
  const seenB = new Set<string>()
  cdsB.forEach((c) => { const k = c.start + '-' + c.end; if (!seenB.has(k)) { seenB.add(k); uniqueCdsB.push(c) } })

  const minPairs = Math.min(uniqueCdsA.length, uniqueCdsB.length)
  for (let i = 0; i < minPairs; i++) {
    plotGroup.append('line')
      .attr('x1', x(relA(uniqueCdsA[i].start + (uniqueCdsA[i].end - uniqueCdsA[i].start) / 2)))
      .attr('x2', x(relB(uniqueCdsB[i].start + (uniqueCdsB[i].end - uniqueCdsB[i].start) / 2)))
      .attr('y1', rowAY + trackHeight / 2 + 2)
      .attr('y2', rowBY - trackHeight / 2 - 2)
      .attr('stroke', '#cbd5e1')
      .attr('stroke-width', 1)
      .attr('stroke-dasharray', '4,3')
      .attr('opacity', 0.6)
  }

  // Measure actual top and bottom label bounds to prevent both top clipping and bottom axis collisions
  let shiftY = 0
  let bottomMost = rowBY + 80
  try {
    const bbA = layerA.node()?.getBBox()
    if (bbA && bbA.height > 0 && bbA.y < margin.top) {
      shiftY = Math.ceil(margin.top - bbA.y)
    }
    const bbB = layerB.node()?.getBBox()
    if (bbB && bbB.height > 0) {
      bottomMost = Math.max(bottomMost, Math.ceil(bbB.y + bbB.height))
    }
  } catch {
    // Fallback if getBBox is unavailable (e.g. non-rendered container)
    bottomMost = rowBY + 150
  }

  if (shiftY > 0) {
    plotGroup.attr('transform', `translate(0, ${shiftY})`)
  }

  const axisY = Math.ceil(bottomMost + shiftY + 22)
  const totalHeight = axisY + 92
  svg.attr('height', totalHeight).attr('viewBox', `0 0 ${width} ${totalHeight}`)

  // X-axis
  svg.append('g')
    .attr('transform', `translate(0, ${axisY})`)
    .call(d3.axisBottom(x).tickFormat((d: any) => {
      const v = Number(d)
      if (v < 0) return ''
      if (v >= 1000) return `${(v / 1000).toFixed(1)}kb`
      return `${Math.round(v)}bp`
    }).ticks(6))
    .attr('class', 'text-slate-800 font-bold')

  svg.append('text')
    .attr('x', margin.left + (width - margin.left - margin.right) / 2)
    .attr('y', axisY + 38)
    .attr('text-anchor', 'middle')
    .attr('class', 'text-xs font-black fill-slate-950 uppercase tracking-widest')
    .text('Relative Position from Gene Start')

  // Legend
  const legY = axisY + 62
  const legG = svg.append('g').attr('transform', `translate(${margin.left + (width - margin.left - margin.right) / 2 - 110}, ${legY})`)
  const addLeg = (lx: number, c: string, t: string, h = 14, w = 18) => {
    const g = legG.append('g').attr('transform', `translate(${lx}, 0)`)
    g.append('rect').attr('width', w).attr('height', h).attr('y', -h / 2).attr('fill', c).attr('rx', 2)
    g.append('text').attr('x', w + 5).attr('y', 3).attr('font-size', '10px').attr('font-weight', '700').attr('fill', '#444').text(t)
  }
  addLeg(0, '#1e293b', 'CDS', 14, 18)
  const intronLeg = legG.append('g').attr('transform', 'translate(60, 0)')
  intronLeg.append('line').attr('x1', 0).attr('x2', 18).attr('y1', 0).attr('y2', 0).attr('stroke', '#64748b').attr('stroke-width', 2)
  intronLeg.append('text').attr('x', 24).attr('y', 3).attr('font-size', '10px').attr('font-weight', '700').attr('fill', '#444').text('Intron')
  addLeg(120, '#94a3b8', 'UTR', 14, 18)
  const snpLeg = legG.append('g').attr('transform', 'translate(180, 0)')
  snpLeg.append('circle').attr('cx', 4).attr('cy', 0).attr('r', 3.5).attr('fill', '#e8412e')
  snpLeg.append('text').attr('x', 13).attr('y', 3).attr('font-size', '10px').attr('font-weight', '700').attr('fill', '#444').text('SNP')
}
