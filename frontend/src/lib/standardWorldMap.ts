export const standardWorldMap = {
  id: 'world-gs-2021-5442',
  imageUrl: `${import.meta.env.BASE_URL}maps/world-gs-2021-5442.jpg`,
  width: 9934,
  height: 7016,
  approvalNumber: 'GS(2021)5442号',
  source: 'http://bzdt.ch.mnr.gov.cn/browse.html?picId=4o28b0625501ad13015501ad2bfc0678',
} as const

const radiansPerDegree = Math.PI / 180
const equatorHalfLength = 165

// Wú Zhōngxìng, Map Projections (1980), pp. 129–138. Each row lists
// latitude, parallel radius and the angle from the central to the edge meridian.
const parallelDesign = [
  [10, 2399.913, 3.9029],
  [15, 1643.348, 5.6360],
  [20, 1201.159, 7.5964],
  [23.5, 1024.159, 8.7978],
  [30, 807.634, 10.8572],
  [40, 618.060, 13.4857],
  [45, 556.629, 14.5329],
  [50, 507.561, 15.4043],
  [60, 430.763, 16.6511],
  [66.5, 388.633, 17.2088],
  [70, 376.078, 17.0626],
  [75, 372.030, 16.1835],
  [80, 388.525, 14.4827],
  [90, 508.062, 9.3451],
] as const

const northernParallels = parallelDesign.map(([latitude, radius, angle]) => ({
  latitude,
  curvature: 1 / radius,
  halfArc: radius * angle * radiansPerDegree,
}))
const parallels = [
  ...northernParallels.map(({ latitude, curvature, halfArc }) => ({
    latitude: -latitude,
    curvature: -curvature,
    halfArc,
  })).reverse(),
  { latitude: 0, curvature: 0, halfArc: equatorHalfLength },
  ...northernParallels,
]

function interpolateParallel(latitude: number) {
  const upper = parallels.findIndex((parallel) => parallel.latitude >= latitude)
  const start = Math.max(0, Math.min(upper - 2, parallels.length - 4))
  const neighbors = parallels.slice(start, start + 4)
  let curvature = 0
  let halfArc = 0
  for (const parallel of neighbors) {
    let weight = 1
    for (const other of neighbors) {
      if (other !== parallel) {
        weight *= (latitude - other.latitude) / (parallel.latitude - other.latitude)
      }
    }
    curvature += weight * parallel.curvature
    halfArc += weight * parallel.halfArc
  }
  return { curvature, halfArc }
}

// The origin and axis scales were measured on this exact JPG. The original
// frame clips the polar edges, so any point beyond it would be in the margin.
const origin = { x: 4982.25, y: 3629.59 }
const scale = 4733 / equatorHalfLength
const extent = { top: 662, bottom: 6594 }

export function projectToStandardWorldMap(longitude: number, latitude: number): [number, number] | undefined {
  if (!Number.isFinite(longitude) || Math.abs(longitude) > 180
    || !Number.isFinite(latitude) || Math.abs(latitude) > 90) return undefined

  // The print map is centered on 150°E, with its seam at 30°W.
  const longitudeOffset = ((longitude - 150 + 540) % 360 - 180) / 180
  const { curvature, halfArc } = interpolateParallel(latitude)
  const arc = halfArc * longitudeOffset * (1.1 - 0.1 * Math.abs(longitudeOffset))
  const angle = curvature * arc
  const xOffset = curvature === 0 ? arc : Math.sin(angle) / curvature
  const yOffset = curvature === 0 ? 0 : 2 * Math.sin(angle / 2) ** 2 / curvature
  const phi = latitude * radiansPerDegree
  const y = origin.y - (1827.82292 * phi + 24.022206 * phi ** 3 + scale * yOffset)
  if (y < extent.top || y > extent.bottom) return undefined

  return [origin.x + scale * xOffset, y]
}
