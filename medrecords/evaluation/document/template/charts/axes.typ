// The number axis of every chart.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": *

// The axis of the shares in every chart of counted values.
#let share-axis(noun) = (label: "share of " + noun, scale: "linear", unit: "share")

#let decade-below(value) = calc.pow(10.0, calc.floor(calc.round(calc.log(value), digits: 9)))

#let decade-above(value) = calc.pow(10.0, calc.ceil(calc.round(calc.log(value), digits: 9)))

#let ends-of(values) = (calc.min(..values), calc.max(..values))

// A single value gets room on either side, a share of the value, or a factor on a
// logarithmic axis when the value is positive. A share stays within 0 to 100%.
#let spread(values, axis) = {
  let (lowest, highest) = ends-of(values)

  if lowest < highest { return values }

  let margin = calc.max(1, calc.abs(lowest)) * chart.lone-margin
  let (below, above) = if axis.scale == "logarithmic" and lowest > 0 {
    (lowest / (1 + chart.lone-margin), lowest * (1 + chart.lone-margin))
  } else {
    (lowest - margin, lowest + margin)
  }

  let inside = axis.unit == "share" and lowest >= 0 and highest <= 1

  if inside { (calc.max(0, below), calc.min(1, above)) } else { (below, above) }
}

// A logarithmic axis with a value at or below zero is symmetric logarithmic, linear
// below the decade of its smallest positive value.
#let spacing(values, axis) = {
  if axis.scale != "logarithmic" { return (kind: "linear", scale: lq.scale.linear()) }

  let positive = values.filter(value => value > 0)

  if positive.len() == values.len() { return (kind: "logarithmic", scale: lq.scale.log()) }

  let threshold = if positive.len() == 0 { 1.0 } else { decade-below(calc.min(..positive)) }

  (kind: "symmetric", scale: lq.scale.symlog(threshold: threshold), threshold: threshold)
}

#let tick-label(tick, places, unit) = {
  if unit == none {
    return if places == none { shortest(tick) } else { padded(tick, calc.max(0, places)) }
  }

  let percent = calc.round(tick * 100, digits: 10)
  let digits = if places == none { shortest(percent) } else { padded(percent, calc.max(0, places - 2)) }

  digits + unit-suffixes.at(unit)
}

// How many steps a position lies from zero.
#let steps-to(position, step) = calc.round(position / step, digits: 9)

// The three spacings each give the limits of an axis and its ticks, as pairs of
// position and label, for a suggested number of ticks. An exact axis ends at its
// values, any other at the ticks or decades around them.

#let linear-ticks(values, axis, suggested, exact, whole) = {
  let (lowest, highest) = ends-of(values)

  let distance = if whole { (min: 1) } else { auto }
  let located = lq.locate-ticks-linear(
    lowest,
    highest,
    num-ticks-suggestion: suggested,
    tick-distance: distance,
  )

  let step = located.tick-distance
  let lim = if exact {
    (lowest, highest)
  } else {
    (calc.floor(steps-to(lowest, step)) * step, calc.ceil(steps-to(highest, step)) * step)
  }

  let first = calc.ceil(steps-to(lim.first(), step))
  let last = calc.floor(steps-to(lim.last(), step))
  let ticks = range(first, last + 1).map(index => index * step)

  let label(tick) = tick-label(tick, located.significant-digits, axis.unit)

  (lim: lim, ticks: ticks.map(tick => (tick, label(tick))))
}

#let logarithmic-ticks(values, axis, suggested, exact) = {
  let (lowest, highest) = ends-of(values)
  let lim = if exact { (lowest, highest) } else { (decade-below(lowest), decade-above(highest)) }

  let located = lq.locate-ticks-log(..lim, num-ticks-suggestion: suggested)
  let places = located.at("significant-digits", default: none)

  (lim: lim, ticks: located.ticks.map(tick => (tick, tick-label(tick, places, axis.unit))))
}

// A symmetric logarithmic axis labels zero and the ticks from its threshold on only.
#let symmetric-ticks(values, axis, threshold, suggested, exact) = {
  let (lowest, highest) = ends-of(values)

  let bottom = if lowest == 0 { 0 } else { -decade-above(-lowest) }
  let top = if highest > 0 { decade-above(highest) } else { threshold }
  let lim = if exact { (lowest, highest) } else { (bottom, top) }

  let located = lq.locate-ticks-symlog(..lim, threshold: threshold, num-ticks-suggestion: suggested)
  let label(tick) = if tick == 0 or calc.abs(tick) >= threshold { tick-label(tick, none, axis.unit) }

  (lim: lim, ticks: located.ticks.sorted().map(tick => (tick, label(tick))))
}

#let located-ticks(values, axis, spaced, suggested, exact, whole) = {
  if spaced.kind == "linear" { return linear-ticks(values, axis, suggested, exact, whole) }

  if spaced.kind == "logarithmic" { return logarithmic-ticks(values, axis, suggested, exact) }

  symmetric-ticks(values, axis, spaced.threshold, suggested, exact)
}

#let caption-of(axis) = {
  if axis.scale != "logarithmic" { return axis.label }
  if axis.label == none { return "logarithmic scale" }

  axis.label + ", logarithmic scale"
}

// Where the labelled ticks are on an axis of a given length, and how far their labels
// reach along it.
#let placed-labels(ticks, lim, transform, length, vertical) = {
  let (start, end) = lim.map(transform)
  let position(tick) = (transform(tick) - start) / (end - start) * length

  let extent(label) = {
    let size = measure(tiny(label))

    if vertical { size.height } else { size.width }
  }

  ticks
    .filter(((tick, label)) => label != none)
    .map(((tick, label)) => (tick: tick, at: position(tick), extent: extent(label)))
}

#let keeps-gap(former, latter) = {
  latter.at - former.at >= (former.extent + latter.extent) / 2 + chart.tick-gap
}

#let labels-fit(labels) = labels.windows(2).all(pair => keeps-gap(..pair))

// The labels that keep the gap to their neighbours. The last label is always kept. From
// the first on, a label is kept when it keeps the gap to the label kept before it and
// to the last one.
#let fitting-labels(labels) = {
  if labels.len() < 2 { return labels }

  let last = labels.last()
  let kept = ()

  for label in labels.slice(0, -1) {
    let clear = kept.len() == 0 or keeps-gap(kept.last(), label)

    if clear and keeps-gap(label, last) { kept.push(label) }
  }

  kept + (last,)
}

// The depth of an axis beside the data area, for its ticks, their labels and its
// caption.
#let depth-of(ticks, caption, vertical) = {
  let labels = ticks.map(((tick, label)) => label).filter(label => label != none)
  let widest = calc.max(0pt, ..labels.map(label => measure(tiny(label)).width))
  let across = if vertical { widest } else { measure(tiny("0")).height }

  let captioned = if caption == none { 0pt } else { chart.label-pad + measure(caption).height }

  chart.tick + chart.tick-pad + across + captioned
}

// How far the labels of the end ticks reach beyond the data area.
#let overhang-of(labels, length) = {
  if labels.len() == 0 { return (before: 0pt, after: 0pt) }

  let (first, last) = (labels.first(), labels.last())

  (
    before: calc.max(0pt, first.extent / 2 - first.at),
    after: calc.max(0pt, last.extent / 2 - (length - last.at)),
  )
}

// The axis `(label, scale, unit)` over its values at a given length. It starts with one
// tick per `tick-room` and drops ticks until neighbouring labels keep `tick-gap`.
// Labels that still collide at the fewest ticks are left out.
#let number-axis(values, axis, length, vertical: false, exact: false, whole: false, captioned: true) = {
  let values = spread(values, axis)
  let spaced = spacing(values, axis)

  let suggested = calc.max(1, calc.floor(length / chart.tick-room))
  let located = located-ticks(values, axis, spaced, suggested, exact, whole)
  let placed(located) = placed-labels(located.ticks, located.lim, spaced.scale.transform, length, vertical)

  while suggested > 1 and not labels-fit(placed(located)) {
    suggested -= 1
    located = located-ticks(values, axis, spaced, suggested, exact, whole)
  }

  let labels = fitting-labels(placed(located))
  let labelled = labels.map(label => label.tick)
  let ticks = located.ticks.map(((tick, label)) => (tick, if tick in labelled { label }))

  let caption = if captioned and caption-of(axis) != none {
    wrapped(tiny(caption-of(axis)), length, at: center)
  }

  (
    scale: spaced.scale,
    lim: located.lim,
    ticks: ticks,
    label: caption,
    length: length,
    depth: depth-of(ticks, caption, vertical),
    overhang: overhang-of(labels, length),
  )
}

// Builds for a room shared with something whose size depends on what is built, and
// builds again until it needs no more room beside it than was reserved.
#let settled(build, needs, beside: 0pt) = {
  let built = build(beside)

  while needs(built) > beside {
    beside = needs(built)
    built = build(beside)
  }

  built
}

// The axis whose data area fills a room together with what is beside it: the
// overhanging label of its last tick, or what the chart sets there when that is wider.
#let filling-axis(values, axis, room, beside: 0pt, ..settings) = settled(
  reserved => number-axis(values, axis, room - reserved, ..settings),
  built => built.overhang.after,
  beside: beside,
)

#let diagram-axis(side, axis) = (
  (side + "scale"): axis.scale,
  (side + "lim"): axis.lim,
  (side + "axis"): (ticks: axis.ticks, subticks: none),
  (side + "label"): axis.label,
)
