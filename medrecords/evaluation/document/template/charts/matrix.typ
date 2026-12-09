// Matrices.

#import "../style.typ": *
#import "../numbers.typ": *
#import "series.typ": arranged, as-series, fitting-columns, widest
#import "../tables.typ": column-blocks, kept

// A cell with its number. A number above zero is shaded in one colour and one below
// zero in another, the deeper the further from zero.
#let shaded(shade) = {
  let colour = if shade.negative { palette.negative } else { palette.series.first() }

  table.cell(
    fill: color.mix((palette.tint, 1 - shade.depth), (colour, shade.depth)),
    tiny-figures(text(fill: if shade.depth > 0.5 { white } else { palette.ink }, shade.printed)),
  )
}

// What every cell prints and how deeply it is shaded. The depth is the size of its
// number relative to the largest size in all the matrices.
#let matrix-shades(series) = {
  let first = series.first()
  let numbers = series.map(one => one.cells).flatten().filter(number => number != none)

  let form = form-of(numbers, unit: first.unit)
  let largest = calc.max(..numbers.map(calc.abs))

  let shade(number) = if number != none {
    (
      printed: in-unit(number, first.unit, form: form),
      depth: if largest > 0 { calc.abs(number) / largest } else { 0 },
      negative: number < 0,
    )
  }

  series.map(one => one.cells.map(row => row.map(shade)))
}

// The widths of the column of row labels, at most a share of the room, and of every
// column of numbers, which are all as wide as the widest number or column label.
#let matrix-widths(first, printed, room) = {
  let inset = 2 * space.tight

  let label-width(label) = calc.min(measure(tiny-figures(label)).width, chart.matrix-label)
  let numbers = calc.max(widest(printed.map(tiny-figures)), ..first.column_labels.map(label-width))

  let labels = widest((first.row_labels + (first.row_label,)).map(tiny-figures))

  (labels: calc.min(labels + inset, room * chart.categories), numbers: numbers + inset, inset: inset)
}

// Some columns of a matrix under their labels, led by the labels of the rows. The page
// breaks between its rows and repeats the column labels.
#let matrix-block(first, shades, widths, block-columns) = {
  let caption = if first.column_label == none { () } else {
    ([], table.cell(colspan: block-columns.len(), tiny-figures(muted(first.column_label))))
  }

  let row-label(label) = tiny-figures(breaking(label, widths.labels - widths.inset))
  let column-label(label) = tiny-figures(breaking(label, widths.numbers - widths.inset))

  let set-cell(shade) = if shade == none { table.cell(fill: none)[] } else { shaded(shade) }
  let rows = first.row_labels.zip(shades).map(((label, row)) => {
    (row-label(label),) + block-columns.map(column => set-cell(row.at(column)))
  })

  table(
    columns: (widths.labels,) + block-columns.len() * (widths.numbers,),
    align: (x, y) => if x == 0 { left + horizon } else { center + horizon },
    stroke: 1pt + white,
    inset: space.tight,
    table.header(
      ..caption,
      muted(row-label(first.row_label)),
      ..block-columns.map(column => column-label(first.column_labels.at(column))),
    ),
    ..rows.flatten(),
  )
}

// The matrices of the keys with a shared shading, each under its key, side by side
// where the room allows. A matrix wider than the room is set in blocks of as many
// columns as fit, one under the other. Together they stay on one page where they fit
// one.
#let draw-matrices(series, room) = {
  let first = series.first()

  let shades = matrix-shades(series)
  let printed = shades.flatten().filter(shade => shade != none).map(shade => shade.printed)

  let widths = matrix-widths(first, printed, room.width)
  let blocks = column-blocks(first.column_labels.len() * (widths.numbers,), room.width - widths.labels)

  let matrix-of(one, shades) = {
    let tables = blocks.map(block-columns => matrix-block(first, shades, widths, block-columns))

    if "key" in one { block(below: space.snug, sticky: true, tiny(scalar(one.key))) }

    tables.join(v(space.loose, weak: true))
  }
  let matrices = series.zip(shades).map(pair => matrix-of(..pair))

  let columns = fitting-columns(series.len(), measure(matrices.first()).width, room.width)
  let body = grid(
    columns: columns * (auto,),
    column-gutter: chart.panel-gap,
    row-gutter: space.loose,
    ..matrices,
  )

  (picture: "matrix", cells: shades, blocks: blocks, body: block(above: 0pt, below: space.snug, kept(body)))
}

#let matrix(results, path) = arranged(
  results.map(as-series),
  path,
  "matrix",
  draw-matrices,
  shared: ("row_labels", "column_labels", "row_label", "column_label", "unit"),
  empty: one => one.cells.flatten().all(number => number == none),
  differing: "labels or unit",
)
