// Histograms.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": *
#import "axes.typ": diagram-axis, filling-axis, number-axis, share-axis
#import "series.typ": *
#import "../tables.typ": kept, numeric-cell, sheet

#let histogram-series(keyed) = {
  let value = keyed.result

  let total = value.counts.sum(default: 0) + value.below_count + value.above_count
  let noun = noun-of(value.count_label)

  own-key(keyed) + (
    total: total,
    noun: noun,
    amount: amount(total, noun),
    shares: value.counts.map(count => if total == 0 { 0 } else { count / total }),
    axis: value.axis,
    edges: value.edges,
    below_count: value.below_count,
    above_count: value.above_count,
    whole_numbers: value.whole_numbers,
    statistics: value.statistics,
  )
}

// A number of the value axis in its unit, written by `digits`: "0.25", or "25%" for a
// share.
#let axis-number(value, unit, digits) = {
  if unit == none { return digits(value) }

  digits(calc.round(value * 100, digits: 10)) + unit-suffixes.at(unit)
}

// The first series as bars and the others as step lines, each at its true width.
#let histogram-marks(series, legend) = {
  let edges = series.first().edges
  let widths = edges.windows(2).map(((lower, upper)) => upper - lower)

  let bars(one, label) = lq.bar(
    edges.slice(0, -1),
    one.shares,
    width: widths,
    align: left,
    fill: one.colour,
    stroke: 0.4pt + white,
    label: label,
  )

  let steps(one, label) = lq.plot(
    edges,
    one.shares + (one.shares.last(),),
    step: end,
    mark: none,
    stroke: chart.step + one.colour,
    label: label,
  )

  series
    .enumerate()
    .map(((place, one)) => {
      let label = if legend { legend-label(one) }

      if place == 0 { bars(one, label) } else { steps(one, label) }
    })
}

#let histogram-diagram(series, axes, legend: true) = lq.diagram(
  width: axes.x.length,
  height: axes.y.length,
  margin: 0%,
  ..diagram-axis("x", axes.x),
  ..diagram-axis("y", axes.y),
  legend: below-axis(axes.x),
  ..histogram-marks(series, legend),
)

// The shared axes of histograms, with the shares of the bars on the vertical axis and
// the bin edges on the horizontal axis. The horizontal axis fills the rest of the width
// of a panel.
#let histogram-axes(series, share-of, columns, room, captioned) = {
  let first = series.first()

  let y-axis = number-axis(
    (0,) + series.map(one => one.shares).flatten(),
    share-of,
    chart.height,
    vertical: true,
    captioned: captioned,
  )

  let x-axis = filling-axis(
    first.edges,
    first.axis,
    panel-room(columns, room) - y-axis.depth,
    exact: true,
    whole: first.whole_numbers,
    captioned: captioned,
  )

  (x: x-axis, y: y-axis)
}

// Every series as bars in a panel of its own, the captions of the shared axes set once.
#let histogram-panels(series, share-of, axes, columns) = {
  let first = series.first()

  let panel(one) = titled(panel-title(one), histogram-diagram((one,), axes, legend: false))
  let panels = panel-grid(
    columns,
    series.map(panel),
    over: shared-caption(share-of),
    under: shared-caption(first.axis, at: center),
  )

  block(above: 0pt, below: space.snug, panels)
}

// All series in one diagram. A series without a key has no legend entry for its number
// of values, so the number is printed in a line over the diagram unless the statistics
// show it.
#let histogram-overlay(series, axes, sticky) = {
  let first = series.first()

  let total = if first.statistics == none and "key" not in first {
    block(above: 0pt, below: space.snug, tiny(first.amount))
  }

  let diagram = with-legend(histogram-diagram(series, axes), series, axes.x.length)

  unbroken(total + diagram, sticky: sticky)
}

// "Outside the axis: 1 synthetic interval below 0.2, 3 synthetic intervals above 5000."
// Integers below the first edge are at most the integer under it, those above the last
// at least the integer over it.
#let outside-line(series, sticky) = {
  let first = series.first()
  let (lowest, highest) = (first.edges.first(), first.edges.last())
  let edge(value) = axis-number(value, first.axis.unit, shortest)
  let (below, above) = if first.whole_numbers {
    ([at #grouped(calc.ceil(lowest) - 1) or less], [at #grouped(calc.floor(highest) + 1) or more])
  } else {
    ([below #edge(lowest)], [above #edge(highest)])
  }

  let part(one, count, side) = {
    let who = if "key" in one [#scalar(one.key) ]

    [#grouped(count) #who#noun-for(count, one.noun) #side]
  }

  let lower = series.filter(one => one.below_count > 0).map(one => part(one, one.below_count, below))
  let upper = series.filter(one => one.above_count > 0).map(one => part(one, one.above_count, above))
  let parts = lower + upper

  if parts.len() > 0 {
    block(above: 0pt, below: space.snug, sticky: sticky, secondary[Outside the axis: #parts.join(", ").])
  }
}

#let statistics-headings = ("n", "mean", "sd", "min", "q1", "median", "q3", "max")

// The statistics of one series under the headings, or "withheld" when it has none. The
// minimum, quartiles and maximum of integers print exactly. Every statistic but the
// count is in the unit of the axis.
#let statistics-cells(one) = {
  let statistics = one.statistics

  if statistics == none {
    let withheld = table.cell(colspan: statistics-headings.len() - 1, align: right, secondary[withheld])

    return (numeric-cell(grouped(one.total)), withheld)
  }

  let deviation = statistics.standard_deviation
  let unit = one.axis.unit

  let ranked = if one.whole_numbers { shortest } else { significant }
  let statistic-cell(value, digits) = numeric-cell(axis-number(value, unit, digits))
  let ranks = (
    statistics.minimum,
    statistics.lower_quartile,
    statistics.median,
    statistics.upper_quartile,
    statistics.maximum,
  )

  (
    numeric-cell(grouped(statistics.count)),
    statistic-cell(statistics.mean, significant),
    if deviation == none { scalar(none) } else { statistic-cell(deviation, significant) },
    ..ranks.map(rank => statistic-cell(rank, ranked)),
  )
}

// One row per series, led by its key when the series have keys.
#let statistics-sheet(series) = {
  if series.all(one => one.statistics == none) { return }

  let keyed = series.all(one => "key" in one)
  let leading(item) = if keyed { (item,) } else { () }

  let cells = series.map(one => leading(scalar(one.at("key", default: none))) + statistics-cells(one))
  let statistics = sheet(
    leading(1fr) + statistics-headings.map(heading => auto),
    leading(left) + statistics-headings.map(heading => right),
    leading("") + statistics-headings,
    cells.flatten(),
  )

  block(above: space.loose, below: 0pt, kept(statistics))
}

// The picture, the line about the values outside its axis, and the statistics. A page
// break never separates them from a single diagram, and panels break only between rows.
#let draw-histograms(series, arrangement, room) = {
  let panels = arrangement == "panels"
  let columns = if panels { panel-columns(series.len(), room.width) } else { 1 }

  let share-of = share-axis(series.first().noun)
  let axes = histogram-axes(series, share-of, columns, room.width, not panels)

  let statistics = statistics-sheet(series)
  let outside = outside-line(series, statistics != none)

  let sticky = outside != none or statistics != none
  let picture = if panels {
    histogram-panels(series, share-of, axes, columns)
  } else {
    histogram-overlay(series, axes, sticky)
  }

  (axes: axes, scale: series.first().axis.scale, body: picture + outside + statistics)
}

#let histogram(results, path) = charted(
  results.map(histogram-series),
  path,
  results.first().result.kind,
  draw-histograms,
  shared: ("edges", "axis", "noun"),
  empty: one => one.total == 0,
  differing: "bins or labels",
)
