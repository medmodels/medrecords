// Charts of labelled rows on one number axis: counts and intervals.
//
// A row has a label and one item per series. The item has what the chart draws and
// prints for the series in that row, or is none when the series does not have the row.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": breaking, muted, tiny, wrapped
#import "axes.typ": diagram-axis, filling-axis
#import "series.typ": *

#let prints-of(rows) = rows.map(row => row.items.map(item => if item != none { item.printed }))

// The measures of a chart of rows in a room. The row labels are left of the marks and
// take at most `categories` of the width. Right of the marks are the numbers of the
// rows, or the last tick label when it reaches further. A row is as tall as its marks
// or its label, and a part has as many rows as fit on the page.
#let row-frame(rows, series, arrangement, room, given-axis, values, beside) = {
  let panels = arrangement == "panels"
  let slots = if panels { 1 } else { series.len() }

  let label-width = calc.min(widest(rows.map(row => tiny(row.label))), room.width * chart.categories)
  let left = label-width + chart.tick + chart.tick-pad

  let label-height(row) = measure(block(width: label-width, tiny(breaking(row.label, label-width)))).height
  let row-height = calc.max(slots * chart.bar-slot, ..rows.map(label-height)) + chart.category-gap

  let columns = if panels { panel-columns(series.len(), room.width - left, beside: beside) } else { 1 }
  let axis = filling-axis(
    values,
    given-axis,
    panel-room(columns, room.width - left),
    beside: beside,
    captioned: not panels,
  )

  (
    panels: panels,
    columns: columns,
    label-width: label-width,
    left: left,
    right: calc.max(beside, axis.overhang.after),
    row-height: row-height,
    part-length: calc.max(1, calc.floor(room.height * chart.tallest / row-height)),
    axis: axis,
  )
}

// A line across the rows at the reference value, over its band, with its label above
// the upper end.
#let value-marks(reference, label, lowest, highest) = {
  let marks = ()

  if reference.band != none {
    let band = lq.fill-between(
      reference.band,
      (lowest, lowest),
      y2: (highest, highest),
      fill: palette.band,
      stroke: none,
      z-index: 0,
    )

    marks.push(band)
  }

  marks.push(lq.vlines(reference.value, stroke: lines.spine, z-index: 1))

  if label != none { marks.push(lq.place(reference.value, highest, align: bottom, pad(bottom: space.hair, label))) }

  marks
}

// Some rows as one diagram of some of the series, their marks one under the other
// within a row. `marks` returns the marks of one series from its items, each with its
// height, and from the height of a row. The label of a reference is set over the
// diagram, which leaves room for every line of it but the first.
#let row-diagram(rows, diagram-series, frame, marks, reference, labelled: true, legend: true) = {
  show: lq.cond-set(lq.grid.with(kind: "x"), stroke: lines.grid)
  show: lq.cond-set(lq.grid.with(kind: "y"), stroke: none)

  let positions = range(rows.len()).rev()
  let (lowest, highest) = (-0.5, rows.len() - 0.5)

  let offset(place) = ((diagram-series.len() - 1) / 2 - place) * chart.bar-slot / frame.row-height
  let items-of(place, one) = rows
    .zip(positions)
    .map(((row, position)) => {
      let item = row.items.at(one.index)

      if item != none { item + (height: position + offset(place)) }
    })
    .filter(item => item != none)

  let label(row) = if labelled {
    block(width: frame.label-width, align(right, breaking(row.label, frame.label-width)))
  }

  let against-label = if reference != none and reference.label != none {
    wrapped(tiny(muted(reference.label)), frame.axis.length, at: center)
  }
  let against = if reference == none { () } else { value-marks(reference, against-label, lowest, highest) }

  let drawn = diagram-series
    .enumerate()
    .map(((place, one)) => marks(one, items-of(place, one), frame.row-height, legend))

  let diagram = lq.diagram(
    width: frame.axis.length,
    height: rows.len() * frame.row-height,
    margin: 0%,
    ..diagram-axis("x", frame.axis),
    ylim: (lowest, highest),
    yaxis: (ticks: positions.zip(rows.map(label)), subticks: none),
    legend: below-axis(frame.axis),
    ..against,
    ..drawn.join(),
  )

  let width = frame.axis.length + frame.right + if labelled { frame.left } else { 0pt }
  let line = measure(tiny[0]).height
  let over = if against-label == none { 0pt } else { measure(against-label).height - line }

  block(width: width, inset: (top: over), align(left, with-legend(diagram, diagram-series, frame.axis.length)))
}

// The chart of rows and its axis. Overlaid series are drawn in one diagram. In panels,
// each series has its own diagram and the panels share the caption of the axis. The
// rows are set in parts that each stay on one page, every part under the caption of the
// rows. Panels are titled over every part, overlaid series get a legend under the first
// part, and only the leftmost diagram labels the rows.
#let row-chart(
  rows,
  series,
  arrangement,
  room,
  marks,
  axis: none,
  values: (),
  caption: none,
  reference: none,
  beside: 0pt,
) = {
  let frame = row-frame(rows, series, arrangement, room, axis, values, beside)

  let numbered = series.enumerate().map(((index, one)) => one + (index: index))
  let diagrams = if frame.panels { numbered.map(one => (one,)) } else { (numbered,) }

  let drawn(part, opening) = diagrams
    .enumerate()
    .map(((place, diagram-series)) => {
      let diagram = row-diagram(
        part,
        diagram-series,
        frame,
        marks,
        reference,
        labelled: calc.rem(place, frame.columns) == 0,
        legend: opening and not frame.panels,
      )

      if frame.panels { titled(panel-title(diagram-series.first()), diagram) } else { diagram }
    })

  let over = if caption != none { tiny(caption) }
  let under = if frame.panels { shared-caption(axis, at: center) }

  let parts = rows
    .chunks(frame.part-length)
    .enumerate()
    .map(((position, part)) => {
      let panels = panel-grid(frame.columns, drawn(part, position == 0), over: over, under: under)

      block(above: 0pt, below: space.snug, panels)
    })

  (axis: frame.axis, body: parts.join())
}
