// Counts.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": *
#import "axes.typ": share-axis
#import "series.typ": *
#import "rows.typ": prints-of, row-chart

#let counts-series(keyed) = {
  let value = keyed.result
  let noun = noun-of(value.count_label)

  own-key(keyed) + (noun: noun, amount: amount(value.total, noun)) + value
}

#let count-of(one, category) = {
  let listed = one.counts.find(counted => counted.value == category)

  if listed == none { 0 } else { listed.count }
}

// What a series counts outside the categories that are shown.
#let remainder-of(one, categories) = one.total - categories.map(value => count-of(one, value)).sum(default: 0)

#let remainder-name(one) = if one.remainder_label == none { "other values" } else { one.remainder_label }

// The rows of counts. The categories come in the order of the first series, then those
// only later series list, cut to the number of rows the entry shows, then the remainder
// row. The item of a series in a row is its share, as a number and as printed.
#let count-rows(series) = {
  let listed = series.map(one => one.counts.map(counted => counted.value)).flatten().dedup()
  let shown = series.first().shown_rows
  let categories = if shown == none { listed } else { listed.slice(0, calc.min(shown, listed.len())) }
  let rows = categories.map(value => (
    label: category(value),
    counts: series.map(one => count-of(one, value)),
  ))

  if series.any(one => remainder-of(one, categories) > 0) {
    rows.push((
      label: muted(remainder-name(series.first())),
      counts: series.map(one => remainder-of(one, categories)),
    ))
  }

  let shares(row) = row.counts.zip(series).map(((count, one)) => count / one.total)
  let form = form-of(rows.map(shares).flatten(), unit: "share")
  let item(share) = (share: share, printed: in-unit(share, "share", form: form))

  rows.map(row => (label: row.label, items: shares(row).map(item)))
}

// The bars of one series, the share printed at the end of every bar.
#let count-marks(one, items, thickness, legend) = {
  let bars = lq.hbar(
    items.map(item => item.share),
    items.map(item => item.height),
    width: thickness,
    fill: one.colour,
    label: if legend { legend-label(one) },
  )

  let shares = items.map(item => lq.place(
    item.share,
    item.height,
    align: left + horizon,
    pad(left: space.hair, tiny-figures(muted(item.printed))),
  ))

  (bars,) + shares
}

// A series without a key has no legend entry for its number of values, so the number is
// printed in a line over the chart.
#let draw-counts(series, arrangement, room) = {
  let first = series.first()

  let rows = count-rows(series)
  let printed = prints-of(rows)
  let marks(one, items, row-height, legend) = count-marks(one, items, chart.bar / row-height, legend)

  let (axis, body) = row-chart(
    rows,
    series,
    arrangement,
    room,
    marks,
    axis: share-axis(first.noun),
    values: (0,) + rows.map(row => row.items.map(item => item.share)).flatten(),
    caption: first.value_label,
    beside: space.hair + widest(printed.flatten().map(tiny-figures)),
  )

  let total = if "key" not in first {
    block(above: 0pt, below: space.snug, sticky: true, tiny(first.amount))
  }

  (axes: (x: axis), printed: printed, body: total + body)
}

#let counts(results, path) = charted(
  results.map(counts-series),
  path,
  "counts",
  draw-counts,
  shared: ("value_label", "noun", "remainder_label"),
  empty: one => one.total == 0,
  differing: "labels",
)
