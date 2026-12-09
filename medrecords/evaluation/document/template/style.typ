// The inputs of the document and the constants used by every module. No logic.

#let report = json(bytes(sys.inputs.report))
#let logo = sys.inputs.logo
#let options = json(bytes(sys.inputs.options))
#let company = options.company

#let palette = (
  navy: rgb("#03045E"),
  tint: rgb("#F0F9FC"),
  ink: rgb("#0F172A"),
  muted: rgb("#64748B"),
  line: rgb("#E2E8F0"),
  axis: rgb("#94A3B8"),
  alert: rgb("#B91C1C"),
  band: rgb("#94A3B833"),
  negative: rgb("#B45309"),
  // A report declares at most as many keys as there are series colours. The three blues
  // of the brand are followed by their counterparts in red: a mid red, a deep red and a
  // light red.
  series: (rgb("#0077B6"), rgb("#03045E"), rgb("#00B4D8"), rgb("#D40F14"), rgb("#880621"), rgb("#FD6237")),
)

#let size = (
  title: 24pt,
  section: 16pt,
  subsection: 13pt,
  minor: 11pt,
  body: 10pt,
  small: 8.5pt,
  tiny: 8pt,
)

#let space = (
  hair: 2pt,
  tight: 4pt,
  snug: 6pt,
  base: 8pt,
  loose: 12pt,
  wide: 24pt,
)

// A table is set in blocks of columns once its text columns would be narrower than
// `text-column`, or than their widest cell where that is narrower still. A word of a
// heading makes a column at most `heading-word` wide and breaks beyond that. The title
// of a figure wraps beyond `figure-title`.
#let width = (
  value: 4cm,
  check: 5cm,
  text-column: 2.5cm,
  heading-word: 4cm,
  figure-title: 3.5cm,
  wordmark: 6cm,
  running-wordmark: 2.4cm,
)

#let lines = (
  hairline: 0.5pt + palette.line,
  rule: 0.5pt + palette.ink,
  spine: 0.6pt + palette.axis,
  grid: 0.5pt + palette.line,
)

#let fonts = (
  text: "Inter",
)

#let cell = (
  across: 0.8em,
  down: 0.6em,
)

// The measures of the charts.
#let chart = (
  // A histogram is this high.
  height: 140pt,

  // A plane is at most this wide and high.
  plane: 11cm,

  // The rows of one part of a chart of rows take at most this share of the page.
  tallest: 70%,

  // The length of a tick, and the padding of its label and of the caption of the axis.
  tick: 3pt,
  tick-pad: 4pt,
  label-pad: 6pt,

  // The least gap between neighbouring tick labels. An axis starts with one tick per
  // `tick-room` and drops ticks until its labels fit.
  tick-gap: 6pt,
  tick-room: 26pt,

  // An axis of one value shows this share of the value on either side of it.
  lone-margin: 0.05,

  // Up to this many series are drawn over each other, more are set in panels. It is
  // at most the number of series colours.
  overlaid: 3,

  // Panels are at least this wide, and at most this many are set in a row.
  panel-least: 4.5cm,
  panels-per-row: 3,
  panel-gap: 9pt,

  // The width a legend entry needs besides its name, for its mark and the insets.
  legend-mark: 28pt,

  // A bar is this thick, and every series has a slot of this height within a row.
  bar: 8pt,
  bar-slot: 10pt,

  // The gap between rows, and the largest share of the width the row labels may take.
  category-gap: 6pt,
  categories: 40%,

  // The thickness of a line and the size of a point.
  step: 1.4pt,
  point: 6pt,

  // A diagonal is drawn through this many positions.
  samples: 64,

  // The band of a curve is faded this far from the colour of its line.
  band-fade: 80%,

  // Column labels make the columns of a matrix at most this wide.
  matrix-label: 2cm,
)

#let numbered-levels = 3

// The decimals of a plain number and of a percentage, and how many more decimals
// numbers printed together take at most.
#let decimals = 3

#let percent-decimals = 1

#let extra-decimals = 3

#let significant-digits = 3

// A float prints its digits between these magnitudes and as a power of ten outside
// them.
#let power-from = 1e12

#let power-below = 1e-12

// Integers group their digits from this many digits on.
#let grouped-from = 5

#let seconds-per = (
  microsecond: 0.000001,
  minute: 60,
  hour: 3600,
  day: 86400,
)
