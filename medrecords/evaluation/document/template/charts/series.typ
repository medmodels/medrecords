// How the series of a picture share it: what they must agree on, their colours, their
// arrangement, their names and their panels.
//
// A series is one result together with its key. The result of an analytic without keys
// is a series without a key.

#import "@preview/lilaq:0.6.0" as lq
#import "../style.typ": *
#import "../numbers.typ": breaking, muted, scalar, secondary, tiny
#import "../anchors.typ": axis-record, rendered
#import "../tables.typ": kept
#import "axes.typ": caption-of

#let widest(bodies) = calc.max(0pt, ..bodies.map(body => measure(body).width))

// What a series has of its own beside its value: its key if it has one, and the
// arrangement and the number of rows that its entry sets.
#let own-key(keyed) = {
  let settings = (
    arrangement: keyed.at("arrangement", default: none),
    shown_rows: keyed.at("shown_rows", default: none),
  )

  if "key" in keyed { (key: keyed.key) + settings } else { settings }
}

#let as-series(keyed) = own-key(keyed) + keyed.result

// A part of a picture that stays on one page.
#let unbroken(body, sticky: false) = block(
  breakable: false,
  above: 0pt,
  below: space.snug,
  sticky: sticky,
  body,
)

#let agree(series, names) = {
  let first = series.first()

  series.all(one => names.all(name => one.at(name) == first.at(name)))
}

#let without-values(series) = {
  let keys = series.map(one => scalar(one.key)).join(", ")

  block(above: space.snug, below: 0pt, secondary[No values for #keys.])
}

// The picture of series of one kind. Series without values are named under it, and
// series that differ in what a picture shares are each drawn on their own. `draw` takes
// the series and the room, the width and the height of page a picture can take, and
// returns the name of the picture, its body and anything else the marker records.
#let arranged(series, path, kind, draw, shared: (), empty: one => false, differing: none) = {
  let present = series.filter(one => not empty(one))
  let absent = series.filter(empty)

  if present.len() == 0 { return rendered(path, kind, "none") + secondary[no values] }

  if not agree(present, shared) {
    let alone(one) = arranged((one,), path + (one.key,), kind, draw)
    let note = secondary[The keys differ in their #differing, so each is drawn on its own.]

    rendered(path, kind, "apart")
    block(above: 0pt, below: space.snug, sticky: true, note)
    present.map(alone).join(v(space.loose, weak: true))
  } else {
    layout(room => {
      let (picture, body, ..record) = draw(present, room)

      rendered(path, kind, picture, ..record)
      body
    })
  }

  if absent.len() > 0 { without-values(absent) }
}

// Series are arranged as their entry sets it. Where it sets nothing, they are drawn
// over each other, or set in panels when there are more of them than are overlaid.
#let arrangement-of(series) = {
  let asked = series.first().arrangement

  if asked != none { asked } else if series.len() > chart.overlaid { "panels" } else { "overlay" }
}

// A key declared by the report has the colour of its position among the keys, in every
// chart. The other series take the remaining colours, in order when overlaid and the
// first one in panels. Where there are more series than colours left, the colours
// repeat.
#let series-colours(series, arrangement) = {
  let colours = palette.series

  let places = series.map(one => if "key" in one { report.keys.position(key => key == one.key) })
  let free = range(colours.len()).filter(index => index not in places)
  let left = if free.len() == 0 { range(colours.len()) } else { free }

  let assigned = ()
  let taken = 0

  for place in places {
    if place != none {
      assigned.push(colours.at(place))
    } else if arrangement == "panels" {
      assigned.push(colours.at(left.first(default: 0)))
    } else {
      assigned.push(colours.at(left.at(calc.rem(taken, left.len()))))
      taken += 1
    }
  }

  assigned
}

// The picture of series told apart by colour. `draw` takes the series in their colours,
// their arrangement and the room, and returns its axes instead of a name, since the
// picture is named by its arrangement.
#let charted(series, path, kind, draw, ..settings) = {
  let draw-coloured(present, room) = {
    let arrangement = arrangement-of(present)

    let colours = series-colours(present, arrangement)
    let coloured = present.zip(colours).map(((one, colour)) => one + (colour: colour))

    let drawn = draw(coloured, arrangement, room)
    let recorded = (
      picture: arrangement,
      series: coloured.map(one => (one.at("key", default: none), one.colour.to-hex())),
      axes: drawn.axes.pairs().map(((side, axis)) => (side, axis-record(axis))).to-dict(),
    )

    drawn + recorded
  }

  arranged(series, path, kind, draw-coloured, ..settings)
}

// The name of a series in a legend, which is its key, followed by its number of values
// if it has one. A series without a key has no name.
#let legend-label(one) = {
  if "key" not in one { return none }

  let amount = one.at("amount", default: none)

  if amount == none { scalar(one.key) } else { [#scalar(one.key), #amount] }
}

// The name of a series over a panel, with the number of values on a line of its own.
#let panel-title(one) = {
  let amount = one.at("amount", default: none)
  let counted = if amount == none { () } else { (tiny(muted(amount)),) }

  stack(dir: ttb, spacing: space.hair, tiny(scalar(one.key)), ..counted)
}

// A diagram whose legend puts as many series in a row as their names fit in. A name
// longer than the row wraps.
#let with-legend(diagram, series, room) = {
  let names = series.map(legend-label).filter(name => name != none)
  let entry = widest(names.map(tiny)) + chart.legend-mark

  let fitting = calc.floor((room + space.tight) / (entry + space.tight))
  let entries = calc.max(1, calc.min(names.len(), fitting))

  let name-width = calc.min(entry, room) - chart.legend-mark

  show lq.selector(lq.legend): set grid(
    columns: entries * (auto, if entry > room { name-width } else { auto }),
    column-gutter: space.tight,
  )
  show lq.selector(lq.legend): legend => breaking(legend, name-width)

  diagram
}

#let below-axis(axis) = (position: left + top, dy: 100% + axis.depth + space.snug)

// How many of a number of panels of a width fit a room side by side, at least one.
#let fitting-columns(count, width, room) = {
  let fitting = calc.floor((room + chart.panel-gap) / (width + chart.panel-gap))

  calc.max(1, calc.min(count, fitting))
}

// How many panels are set in a row: as many as fit at their least width plus what is
// beside each, and at most `panels-per-row`.
#let panel-columns(count, room, beside: 0pt) = {
  let fitting = fitting-columns(count, chart.panel-least + beside, room)

  calc.min(fitting, chart.panels-per-row)
}

#let panel-room(columns, room) = (room - (columns - 1) * chart.panel-gap) / columns

// Panels in rows, kept on one page if they fit. Otherwise the page breaks between rows,
// never inside a panel, and the content over and under the panels is repeated on every
// page.
#let panel-grid(columns, panels, over: none, under: none) = {
  let across(body) = grid.cell(colspan: columns, align: left, body)
  let header = if over == none { () } else { (grid.header(across(over)),) }
  let footer = if under == none { () } else { (grid.footer(across(under)),) }

  let rows = calc.ceil(panels.len() / columns)
  let gutters = header.len() * (space.snug,) + (rows - 1) * (space.loose,) + footer.len() * (space.snug,)

  kept(grid(
    columns: columns * (auto,),
    column-gutter: chart.panel-gap,
    row-gutter: if gutters.len() == 0 { 0pt } else { gutters },
    align: bottom,
    ..header,
    ..panels.map(panel => block(breakable: false, panel)),
    ..footer,
  ))
}

// A title over a body, no wider than the body.
#let titled(title, body) = {
  let room = measure(body).width

  stack(dir: ttb, spacing: space.snug, block(width: room, breaking(title, room)), body)
}

// The caption of an axis, set once for the panels that share the axis.
#let shared-caption(axis, at: left) = {
  let caption = caption-of(axis)

  if caption != none { align(at, tiny(caption)) }
}
