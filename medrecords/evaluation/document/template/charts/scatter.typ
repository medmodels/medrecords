// Scatters.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": breaking, scalar, secondary, tiny
#import "series.typ": *
#import "planes.typ": plane-picture

// A scatter as a series. A labelled point is numbered by the position of its label,
// counted on from the labelled points of the series before, so that a number names one
// point of the picture.
#let scatter-series(keyed, numbered-before) = {
  let value = keyed.result

  let numbered = value.labels.enumerate().map(((position, item)) => (
    number: numbered-before + position + 1,
    label: item.label,
    point: value.points.at(item.index),
  ))

  own-key(keyed) + (points: value.points, numbered: numbered, x: value.x, y: value.y, reference: value.reference)
}

#let numbered-of(series) = series.map(one => one.numbered).join()

#let point-number(point) = {
  let number = text(weight: "semibold", tiny(str(point.number)))

  lq.place(
    point.point.first(),
    point.point.last(),
    pad(left: chart.point / 2 + space.hair, number),
    align: left + horizon,
  )
}

// The points of every series in its colour, the labelled ones with their numbers.
#let scatter-marks(series, legend) = {
  let points = series.map(one => lq.scatter(
    one.points.map(point => point.first()),
    one.points.map(point => point.last()),
    color: one.colour,
    size: chart.point,
    stroke: 0.5pt + white,
    clip: false,
    label: if legend { legend-label(one) },
  ))

  points + numbered-of(series).map(point-number)
}

// The labels of the numbered points as a list in the order of their numbers, in the
// given number of columns, with no label wider than the given width. The page breaks
// between its lines.
#let point-labels(series, label-width, columns: 1) = {
  let numbered = numbered-of(series).sorted(key: point => point.number)

  let widest-label = widest(numbered.map(point => tiny(point.label)))
  let fitted = calc.min(widest-label, label-width)

  let cells = numbered.map(point => (strong(str(point.number)), breaking(point.label, fitted)))

  tiny(grid(
    columns: columns * (auto, fitted),
    column-gutter: space.tight,
    row-gutter: space.tight,
    ..cells.flatten(),
  ))
}

// The labels are set beside the picture where they fit beside it, no wider than the
// room leaves and no taller than the picture. Otherwise they are set under it, in as
// many columns as fit the room.
#let with-labels(picture, series, room) = {
  let numbers = widest(numbered-of(series).map(point => tiny(strong(str(point.number))))) + space.tight
  let labels = point-labels(series, room - numbers)

  let (drawn, listed) = (measure(picture), measure(labels))

  if drawn.width + space.loose + listed.width <= room and listed.height <= drawn.height {
    return unbroken(grid(columns: 2, column-gutter: space.loose, picture, labels))
  }

  let columns = calc.floor((room + space.loose) / (listed.width + space.loose))

  picture
  block(
    above: space.base,
    below: space.snug,
    point-labels(series, room - numbers, columns: calc.max(1, columns)),
  )
}

#let draw-scatter(series, arrangement, room) = {
  let points = series.map(one => one.points).join()
  let xs = points.map(point => point.first())
  let ys = points.map(point => point.last())

  let (axes, picture) = plane-picture(series, arrangement, room.width, xs, ys, scatter-marks)
  let labelled = numbered-of(series).len() > 0

  (axes: axes, body: if labelled { with-labels(picture, series, room.width) } else { picture })
}

#let scatter(results, path) = {
  let labelled-before(index) = results.slice(0, index).map(keyed => keyed.result.labels.len()).sum(default: 0)

  charted(
    results.enumerate().map(((index, keyed)) => scatter-series(keyed, labelled-before(index))),
    path,
    "scatter",
    draw-scatter,
    shared: ("x", "y", "reference"),
    empty: one => one.points.len() == 0,
    differing: "axes or reference",
  )
}
