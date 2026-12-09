// Charts in a plane of two number axes: scatters and curves.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": muted, tiny, wrapped
#import "axes.typ": diagram-axis, number-axis, settled
#import "series.typ": *

// The two axes of a plane with the given side length. With a diagonal, both axes cover
// the values of both, and axes with the same scale end at the same values so that the
// diagonal runs from corner to corner.
#let square-axes(xs, ys, first, side, captioned) = {
  let x-axis(values, ..settings) = {
    number-axis(values, first.x, side, captioned: captioned, ..settings)
  }
  let y-axis(values, ..settings) = {
    number-axis(values, first.y, side, vertical: true, captioned: captioned, ..settings)
  }
  let reference = first.reference

  if reference == none { return (x: x-axis(xs), y: y-axis(ys)) }

  let band = if reference.band == none { () } else { reference.band.flatten() }
  let every = xs + ys + band
  let (x, y) = (x-axis(every), y-axis(every))

  if first.x.scale != first.y.scale { return (x: x, y: y) }

  let lowest = calc.min(x.lim.first(), y.lim.first())
  let highest = calc.max(x.lim.last(), y.lim.last())
  let shared = every + (lowest, highest)

  (x: x-axis(shared, exact: true), y: y-axis(shared, exact: true))
}

// The axes of the square plane of a chart in a room. The plane takes the width left
// beside the vertical axis, up to `chart.plane`.
#let plane-axes(xs, ys, first, room, captioned: true) = settled(
  beside => square-axes(xs, ys, first, calc.min(room - beside, chart.plane), captioned),
  axes => axes.y.depth + axes.x.overhang.after,
)

// The diagonal over the range both axes show, drawn through sampled points so that it
// is correct on axes with different scales, with its band under it and its label at its
// upper end.
#let diagonal-marks(reference, x-axis, y-axis) = {
  let (forward, inverse) = (x-axis.scale.transform, x-axis.scale.inverse)
  let start = forward(calc.max(x-axis.lim.first(), y-axis.lim.first()))
  let end = forward(calc.min(x-axis.lim.last(), y-axis.lim.last()))

  let sample(step) = inverse(start + (end - start) * step / chart.samples)
  let positions = range(chart.samples + 1).map(sample)

  let marks = ()

  if reference.band != none {
    let (xs, lower, upper) = range(3).map(part => reference.band.map(step => step.at(part)))

    marks.push(lq.fill-between(xs, lower, y2: upper, fill: palette.band, stroke: none, z-index: 0))
  }

  marks.push(lq.plot(positions, positions, mark: none, stroke: lines.spine, z-index: 1))

  if reference.label != none {
    let words = wrapped(tiny(muted(reference.label)), x-axis.length / 2, at: right)
    let label = pad(right: space.tight, bottom: space.hair, words)

    marks.push(lq.place(positions.last(), positions.last(), align: right + bottom, label))
  }

  marks
}

#let plane-diagram(axes, reference, marks) = {
  let against = if reference == none { () } else { diagonal-marks(reference, axes.x, axes.y) }

  lq.diagram(
    width: axes.x.length,
    height: axes.y.length,
    margin: 0%,
    ..diagram-axis("x", axes.x),
    ..diagram-axis("y", axes.y),
    legend: below-axis(axes.x),
    ..against,
    ..marks,
  )
}

// The picture of series in a plane, with its axes: all of them in one diagram when
// overlaid, each in a panel on the same axes otherwise, the captions of the axes set
// once over and under the panels. `marks` returns the marks of the series of one
// diagram, named for a legend or not.
#let plane-picture(series, arrangement, room, xs, ys, marks) = {
  let first = series.first()
  let diagram(diagram-series, axes, legend) = {
    plane-diagram(axes, first.reference, marks(diagram-series, legend))
  }

  if arrangement == "overlay" {
    let axes = plane-axes(xs, ys, first, room)
    let overlay = with-legend(diagram(series, axes, true), series, axes.x.length)

    return (axes: axes, picture: unbroken(overlay))
  }

  let columns = panel-columns(series.len(), room)
  let axes = plane-axes(xs, ys, first, panel-room(columns, room), captioned: false)

  let panel(one) = titled(panel-title(one), diagram((one,), axes, false))
  let panels = panel-grid(
    columns,
    series.map(panel),
    over: shared-caption(first.y),
    under: shared-caption(first.x, at: center),
  )

  (axes: axes, picture: block(above: 0pt, below: space.snug, panels))
}
