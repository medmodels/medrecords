// Tables and sheets.

#import "style.typ": *
#import "numbers.typ": *
#import "anchors.typ": entry-link, rendered

#let numeric-cell(body) = text(number-width: "tabular", body)

#let stacked-lines(printed, first: body => body) = stack(
  dir: ttb,
  spacing: space.tight,
  first(printed.first()),
  ..printed.slice(1).map(secondary),
)

// Splits columns into blocks no wider than the room, each with as many columns as fit,
// in order, and at least one.
#let column-blocks(widths, room) = {
  let blocks = ((),)
  let taken = 0pt

  for (index, width) in widths.enumerate() {
    if blocks.last().len() > 0 and taken + width > room {
      blocks.push(())
      taken = 0pt
    }

    blocks.last().push(index)
    taken += width
  }

  blocks
}

#let column-span(item) = {
  let spanning = type(item) == content and item.func() == table.cell

  if spanning { item.at("colspan", default: 1) } else { 1 }
}

// Every cell with the column it starts in and the number of columns it spans.
#let placed-cells(count, cells) = {
  let placed = ()
  let position = 0

  for item in cells {
    let span = column-span(item)

    placed.push((item: item, start: calc.rem(position, count), span: span))
    position += span
  }

  placed
}

// A heading wraps at its spaces; one that is not plain text stays on one line.
#let words-of(heading) = if type(heading) == str { heading.split(" ") } else { (heading,) }

// The columns of a sheet, each with the width it needs. That is the width of its widest
// cell or of the longest word of its heading, and a word longer than `heading-word`
// breaks. A text column wraps, so it needs at most `text-column`.
#let sheet-columns(columns, aligns, headings, placed) = {
  let inset = 2 * cell.across.to-absolute()

  let word-width(word) = calc.min(measure(text(weight: "semibold", word)).width, width.heading-word)
  let widest-cell(index) = {
    let own = placed.filter(placed-cell => placed-cell.start == index and placed-cell.span == 1)

    calc.max(0pt, ..own.map(placed-cell => measure(placed-cell.item).width))
  }

  range(columns.len()).map(index => {
    let wraps = columns.at(index) != auto
    let heading = headings.at(index)
    let needed = calc.max(widest-cell(index), ..words-of(heading).map(word-width)) + inset

    (
      index: index,
      wraps: wraps,
      align: aligns.at(index),
      heading: heading,
      needs: if wraps { calc.min(needed, width.text-column) } else { needed },
    )
  })
}

// A cell spanning several columns, narrowed to span fewer.
#let narrowed(item, span) = {
  let fields = item.fields() + (colspan: span)
  let body = fields.remove("body")

  table.cell(..fields, body)
}

// Some columns of a sheet as one table. A number column is as wide as it needs; the
// text columns share the rest of the room and break words longer than they are. The
// page breaks between rows, not inside one.
#let sheet-block(block-columns, placed, room) = {
  let inset = 2 * cell.across.to-absolute()

  let wrapping = block-columns.filter(column => column.wraps)
  let taken = block-columns.filter(column => not column.wraps).map(column => column.needs).sum(default: 0pt)
  let text-width = if wrapping.len() > 0 { calc.max(0pt, (room - taken) / wrapping.len() - inset) }

  let fitted(item, column) = if column.wraps { breaking(item, text-width) } else { item }
  let heading(column) = breaking(column.heading, if column.wraps { text-width } else { width.heading-word })

  let in-block(placed-cell) = {
    let (item, start, span) = placed-cell
    let spanned = block-columns.filter(column => start <= column.index and column.index < start + span)

    if spanned.len() == 0 { return () }

    if span == 1 { (fitted(item, spanned.first()),) } else { (narrowed(item, spanned.len()),) }
  }

  set table.cell(breakable: false)

  table(
    columns: block-columns.map(column => if column.wraps { 1fr } else { column.needs }),
    align: block-columns.map(column => column.align + top),
    fill: (x, y) => if y == 0 { palette.tint } else { none },
    stroke: (x, y) => if y > 1 { (top: lines.hairline) },
    inset: (x: cell.across, y: cell.down),
    table.header(..block-columns.map(heading), repeat: true),
    ..placed.map(in-block).flatten(),
  )
}

// The table style of the report. The header row is tinted and repeated on every page,
// the body rows are separated by hairlines, and the text is set small. An auto column
// is as wide as its widest cell or the longest word of its heading. The other columns
// contain text, share the rest of the width and wrap.
//
// A sheet whose columns need more than the page is wide is set in blocks of as many
// columns as fit, one under the other. The first column names the rows, so it leads
// every block.
#let sheet(columns, aligns, headings, cells) = {
  show table.cell.where(y: 0): set text(weight: "semibold", fill: palette.navy)
  set text(size: size.small)

  layout(available => {
    let placed = placed-cells(columns.len(), cells)
    let (leading, ..others) = sheet-columns(columns, aligns, headings, placed)

    let blocks = column-blocks(others.map(column => column.needs), available.width - leading.needs)
    let columns-of(indices) = (leading,) + indices.map(index => others.at(index))

    blocks
      .map(indices => sheet-block(columns-of(indices), placed, available.width))
      .join(v(space.loose, weak: true))
  })
}

#let deflist(items) = grid(
  columns: (auto, 1fr),
  column-gutter: space.loose,
  row-gutter: space.tight,
  align: (left + top, left + top),
  ..items.map(((name, value)) => (text(fill: palette.muted, name), value)).flatten(),
)

// A block that breaks across pages only when it is taller than a page.
#let kept(body) = layout(available => {
  let height = measure(body, width: available.width).height

  block(breakable: height > available.height, body)
})

#let is-path(value) = kind-of(value) == "path"

#let column-of(rows, index) = rows.map(row => row.at(index))

// A column is numeric when every value in it is a number.
#let numeric-columns(count, rows) = range(count).map(index => {
  let values = column-of(rows, index).filter(value => value != none and kind-of(value) != "failure")

  values.len() > 0 and values.all(numeric)
})

// Numeric columns are set to the right, as wide as their numbers; the columns of text
// share the rest of the width.
#let column-aligns(numerics) = numerics.map(is-numeric => if is-numeric { right } else { left })

#let column-widths(numerics) = numerics.map(is-numeric => if is-numeric { auto } else { 1fr })

// The form of every column. The confidence level of intervals is said once for the
// whole table, when all its intervals share it.
#let column-forms(value, rows) = {
  let level = shared-level(rows.flatten())

  range(value.headings.len()).map(index => {
    form-of(column-of(rows, index), unit: value.units.at(index)) + (level: level)
  })
}

// The printed lines of every cell of the rows, each in the form of its column, or none
// for a path.
#let row-prints(value, forms, rows) = {
  let printed(index, item) = if not is-path(item) {
    lines-of(item, unit: value.units.at(index), form: forms.at(index), empty: "")
  }

  rows.map(row => row.enumerate().map(indexed => printed(..indexed)))
}

// One cell of a table: a reference as a breadcrumb, a null as an empty cell.
#let table-cell(value, printed, within) = {
  if is-path(value) { return entry-link(value.names, within, words: value.text) }

  if numeric(value) { numeric-cell(stacked-lines(printed)) } else { stacked-lines(printed) }
}

#let row-cells(row, prints, within) = row.zip(prints).map(pair => table-cell(..pair, within))

#let omitted-line(omitted) = {
  if omitted > 0 { block(above: space.tight, below: 0pt, secondary[and #amount(omitted, "more rows")]) }
}

// A table cut to the number of rows its entry shows, with the number of rows left out.
#let cut-to(value, shown) = {
  let printed = if shown == none { value.rows } else { value.rows.slice(0, calc.min(shown, value.rows.len())) }

  value + (rows: printed, omitted_rows: value.rows.len() - printed.len())
}

// A Table. Path cells are breadcrumbs relative to the section of the table. A table
// without rows prints "none", and a table cut to the rows its entry shows ends with
// "and N more rows". Number formats are chosen over the printed rows. `keyed` has the
// table as its result and the number of rows its entry shows.
#let tabular(keyed, path, within) = {
  let value = cut-to(keyed.result, keyed.shown_rows)
  let empty = value.headings.len() == 0 or value.rows.len() + value.omitted_rows == 0

  if empty { return rendered(path, "table", "table") + secondary[none] }

  let headings = value.headings.map(str)

  let forms = column-forms(value, value.rows)
  let prints = row-prints(value, forms, value.rows)
  let cells = value.rows.zip(prints).map(pair => row-cells(..pair, within))

  let numerics = numeric-columns(headings.len(), value.rows)

  rendered(path, "table", "table", printed: prints)
  sheet(column-widths(numerics), column-aligns(numerics), headings, cells.flatten())
  omitted-line(value.omitted_rows)
  level-note(forms.first().level)
}

// Keyed tables with equal headings as one table, with the key in the first column. The
// rows of each key are cut to the rows its entry shows and followed by a row with the
// number of rows left out.
#let stacked-table(keyed-tables, path, within) = {
  let results = keyed-tables.map(keyed => keyed + (result: cut-to(keyed.result, keyed.shown_rows)))
  let first = results.first().result
  let headings = ("",) + first.headings.map(str)

  let rows = results.map(keyed => keyed.result.rows).sum(default: ())
  let forms = column-forms(first, rows)

  let omitted-row(keyed) = {
    let omitted = keyed.result.omitted_rows

    if omitted == 0 { return () }

    let note = secondary[and #amount(omitted, "more rows") of #scalar(keyed.key)]

    (table.cell(colspan: headings.len(), note),)
  }

  let cells-of(keyed, prints) = {
    let cells = keyed.result.rows.zip(prints).map(pair => (scalar(keyed.key),) + row-cells(..pair, within))

    cells.flatten() + omitted-row(keyed)
  }

  let prints = results.map(keyed => row-prints(first, forms, keyed.result.rows))
  let cells = results.zip(prints).map(pair => cells-of(..pair))

  let numerics = (false,) + numeric-columns(first.headings.len(), rows)

  rendered(path, "table", "table", printed: prints.join())
  sheet(column-widths(numerics), column-aligns(numerics), headings, cells.flatten())
  level-note(forms.first().level)
}
