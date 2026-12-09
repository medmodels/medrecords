// The pictures: one drawing per kind of value.

#import "@preview/lilaq:0.6.0" as lq
#import "style.typ": *
#import "numbers.typ": kind-of
#import "charts/histogram.typ": histogram
#import "charts/counts.typ": counts
#import "charts/scatter.typ": scatter
#import "charts/curve.typ": curve
#import "charts/intervals.typ": intervals
#import "charts/matrix.typ": matrix

#let chart-style(body) = {
  show: lq.theme.skyline
  show: lq.set-spine(stroke: lines.spine)
  show: lq.set-tick(stroke: lines.spine, inset: 0pt, outset: chart.tick)
  show lq.selector(lq.tick-label): set text(fill: palette.muted, size: size.tiny)
  show lq.selector(lq.label): set text(fill: palette.ink, size: size.tiny)
  show: lq.set-grid(stroke: lines.grid)
  show: lq.cond-set(lq.grid.with(kind: "x"), stroke: none)
  show: lq.set-tick(pad: chart.tick-pad)
  show: lq.set-label(pad: chart.label-pad)
  show: lq.set-legend(stroke: none, fill: none, inset: 0pt, pad: 0pt)
  show lq.selector(lq.legend): set text(size: size.tiny)
  show math.equation: set text(font: fonts.text)

  body
}

// The drawing of every kind of value that is drawn. Each takes the results of its kind
// with their keys and the path of their entry.
#let drawings = (
  histogram: histogram,
  counts: counts,
  scatter: scatter,
  curve: curve,
  intervals: intervals,
  matrix: matrix,
)

// The name of the drawing of a value, none for a value that is not drawn.
#let drawn-as(value) = {
  let kind = kind-of(value)

  if kind in drawings.keys() { kind }
}

#let picture(svg, description) = {
  let drawing = image(bytes(svg), format: "svg")

  layout(area => {
    let natural = measure(drawing)
    let ratio = calc.min(1.0, area.width / natural.width, area.height * chart.tallest / natural.height)

    image(bytes(svg), format: "svg", width: natural.width * ratio, alt: description)
  })
}
