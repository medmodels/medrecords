// Intervals.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": *
#import "series.typ": *
#import "rows.typ": prints-of, row-chart

#let interval-labels(series) = series.map(one => one.rows.map(row => row.label)).flatten().dedup()

// How many of the rows of intervals are left out, by the number of rows the entry shows.
#let omitted-intervals(series) = {
  let shown = series.first().shown_rows

  if shown == none { 0 } else { calc.max(0, interval-labels(series).len() - shown) }
}

// The rows of intervals. The labels come in the order of the first series, then those
// only later series list, cut to the number of rows the entry shows. The item of a
// series in a row is its measurement, with the estimate and interval printed in the
// form of all the rows.
#let interval-rows(series, form) = {
  let listed = interval-labels(series)
  let labels = listed.slice(0, listed.len() - omitted-intervals(series))

  let item(one, label) = {
    let own = one.rows.find(row => row.label == label)

    if own == none { return none }

    let numbers = measured(own.measurement, form: form)

    (measurement: own.measurement, printed: (estimate: numbers.estimate, interval: numbers.interval))
  }

  labels.map(label => (label: label, items: series.map(one => item(one, label))))
}

// The estimates, the ends of the intervals and the reference with its band, which the
// axis of intervals must cover.
#let interval-values(series) = {
  let measurements = series.map(one => one.rows.map(row => row.measurement)).flatten()
  let marked = measurements.map(one => (one.value, one.lower, one.upper)).flatten()

  let reference = series.first().reference
  let referred = if reference == none { () } else { (reference.value,) + reference.band }

  (marked + referred).filter(number => number != none)
}

// The widths of the two columns of numbers right of the marks, and the width both need
// together beside the data area.
#let number-widths(rows) = {
  let printed = prints-of(rows).flatten().filter(numbers => numbers != none)

  let width-of(piece) = widest(printed.map(numbers => tiny-figures(numbers.at(piece))))
  let (estimate, interval) = (width-of("estimate"), width-of("interval"))

  let beside = space.snug + estimate + if interval > 0pt { space.tight + interval } else { 0pt }

  (estimate: estimate, interval: interval, beside: beside)
}

// The estimate and the interval of a mark in numbers, each in a column of its own.
#let interval-numbers(printed, widths) = {
  let estimate = box(width: widths.estimate, align(right, printed.estimate))
  let interval = if widths.interval > 0pt {
    box(width: widths.interval, align(right, muted(printed.interval)))
  }

  tiny-figures(stack(dir: ltr, spacing: space.tight, estimate, interval))
}

// The marks of one series. Every interval is a line and every estimate a dot, and both
// are printed as numbers at the right end of the row, level with the mark.
#let interval-marks(one, items, widths, legend) = {
  let bounded = items.filter(item => item.measurement.lower != none and item.measurement.upper != none)
  let spans = bounded.map(item => lq.line(
    (item.measurement.lower, item.height),
    (item.measurement.upper, item.height),
    stroke: chart.step + one.colour,
  ))

  let dots = lq.scatter(
    items.map(item => item.measurement.value),
    items.map(item => item.height),
    color: one.colour,
    size: chart.point,
    mark: "o",
    stroke: 0.5pt + white,
    z-index: 3,
    label: if legend { legend-label(one) },
  )

  let numbers = items.map(item => lq.place(
    100%,
    item.height,
    align: left + horizon,
    pad(left: space.snug, interval-numbers(item.printed, widths)),
  ))

  spans + (dots,) + numbers
}

#let draw-intervals(series, arrangement, room) = {
  let first = series.first()

  let form = form-of(series.map(one => one.rows.map(row => row.measurement)).flatten())
  let rows = interval-rows(series, form)
  let widths = number-widths(rows)
  let marks(one, items, row-height, legend) = interval-marks(one, items, widths, legend)

  let (axis, body) = row-chart(
    rows,
    series,
    arrangement,
    room,
    marks,
    axis: first.axis,
    values: interval-values(series),
    reference: first.reference,
    beside: widths.beside,
  )

  let omitted = omitted-intervals(series)
  let left-out = if omitted > 0 { block(above: space.tight, below: 0pt, secondary[and #amount(omitted, "more rows")]) }

  (axes: (x: axis), printed: prints-of(rows), body: body + left-out + level-note(form.level))
}

#let intervals(results, path) = charted(
  results.map(as-series),
  path,
  "intervals",
  draw-intervals,
  shared: ("axis", "reference"),
  empty: one => one.rows.len() == 0,
  differing: "axis or reference",
)
