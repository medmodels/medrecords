// Curves.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "series.typ": *
#import "planes.typ": plane-picture

#let xs-of(one) = one.points.map(point => point.first())

#let ys-of(one) = one.points.map(point => point.last())

#let band-of(one) = lq.fill-between(
  xs-of(one),
  one.band.map(ends => ends.first()),
  y2: one.band.map(ends => ends.last()),
  fill: one.colour.transparentize(chart.band-fade),
  stroke: none,
  z-index: 0,
)

// Every curve as a line through its points, in its colour, over its band. A curve of
// one point has no line, so the point is marked.
#let curve-marks(series, legend) = {
  let bands = series.filter(one => one.band != none).map(band-of)
  let curves = series.map(one => lq.plot(
    xs-of(one),
    ys-of(one),
    mark: if one.points.len() == 1 { "o" },
    mark-size: chart.point,
    color: one.colour,
    stroke: chart.step + one.colour,
    label: if legend { legend-label(one) },
  ))

  bands + curves
}

#let draw-curves(series, arrangement, room) = {
  let bands = series.map(one => one.band).filter(band => band != none).flatten()
  let xs = series.map(xs-of).join()
  let ys = series.map(ys-of).join() + bands

  let (axes, picture) = plane-picture(series, arrangement, room.width, xs, ys, curve-marks)

  (axes: axes, body: picture)
}

#let curve(results, path) = charted(
  results.map(as-series),
  path,
  "curve",
  draw-curves,
  shared: ("x", "y", "reference"),
  empty: one => one.points.len() == 0,
  differing: "axes or reference",
)
