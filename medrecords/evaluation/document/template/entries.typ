// How entries are set: headings, listings, captions, checks and the appendix.

#import "style.typ": *
#import "numbers.typ": *
#import "anchors.typ": breadcrumb, entry-label, label-of, prose, rendered
#import "tables.typ": kept, numeric-cell, sheet, stacked-lines, stacked-table, tabular
#import "charts.typ": drawings, drawn-as, picture

#let failure-details = options.failure_details
#let run-details = options.run_details
#let section-breaks = options.section_breaks

// A result by key has one result per key, which are set together.
#let is-keyed(entry) = kind-of(entry.result) == "by_key"

#let results-of(entry) = entry.result.results

#let emphasized(body) = strong(body)

#let alert(body) = strong(text(fill: palette.alert, body))

#let stacked(items) = stack(dir: ttb, spacing: space.tight, ..items)

#let is-assessment(value) = kind-of(value) == "assessment"

#let is-failure(value) = kind-of(value) == "failure"

// A wide value takes the width of the page: a table, a text, a plot, and every value
// that is drawn.
#let is-wide(value) = kind-of(value) in ("table", "text", "plot") or drawn-as(value) != none

// How a value is set: as a table, as a text, drawn as a picture, or in lines when it is
// not wide.
#let set-as(value) = {
  let kind = kind-of(value)

  if kind in ("table", "text") { kind } else if is-wide(value) { "picture" } else { "lines" }
}

// Results by key without a wide value are set as one table, a row per key.
#let in-rows(results) = results.all(keyed => not is-wide(keyed.result))

#let layout-of(entry) = entry.at("layout", default: "headed")

#let score-title(body) = text(fill: palette.ink, body)

#let chart-title(body) = text(weight: "semibold", fill: palette.ink, body)

// The exception of a failure, after the analytic that raised it where that is known.
#let exception-text(failure) = {
  let cause = failure.at("cause", default: none)
  let raised = failure.exception_type + ": " + failure.message

  if cause == none { raised } else { cause + " failed. " + raised }
}

#let exception(failure) = secondary(exception-text(failure))

#let not-computed = secondary[not computed]

// "not computed" after what failed, and the exception under it with failure_details.
#let failure-text(failure, lead: none) = {
  let line = if lead == none { not-computed } else { [#lead #not-computed] }

  if failure-details { stacked((line, exception(failure))) } else { line }
}

// The heading of an entry, labelled by its path. Headings on the outer three levels are
// numbered. Deeper ones have no number, are left out of the contents and get no
// bookmark.
#let entry-heading(depth, title, path, numbered) = {
  let listed = numbered and depth <= numbered-levels

  [#heading(
      level: depth,
      numbering: if listed { "1.1" } else { none },
      outlined: listed,
      bookmarked: listed,
      title,
    ) #entry-label(path)]
}

#let description-block(description) = {
  if description != none {
    block(width: 100%, above: 0pt, below: space.base, sticky: true, prose(description))
  }
}

// Title, description and failure of an entry, with the title in the given style. A
// result without a title is called by its name where `named`, and has no title line
// otherwise. None when there is nothing to print.
#let captioned(entry, titled: emphasized, named: true) = {
  let title = if named { label-of(entry) } else { entry.title }
  let items = if title == none { () } else { (titled(title),) }

  if entry.description != none { items.push(secondary(prose(entry.description))) }

  if is-failure(entry.result) and failure-details {
    items.push(exception(entry.result))
  }

  if items.len() > 0 { block(stacked(items)) }
}

#let anchor(path) = [#metadata(none) #entry-label(path)]

// The caption of an entry, labelled by the entry's path.
#let caption(entry, path, titled: emphasized) = [#captioned(entry, titled: titled) #entry-label(path)]

#let figures-of(value, body) = if numeric(value) { numeric-cell(body) } else { body }

// What a value prints, line by line; none for a failure.
#let printed-of(value, form: auto) = if not is-failure(value) { lines-of(value, form: form) }

// The printed lines of a value, the first emphasized.
#let value-lines(value, printed) = figures-of(plain-of(value), stacked-lines(printed, first: emphasized))

// The verdict and the requirement an assessment prints: "passed" or "failed" and the
// requirement after "required:", or its own labels and the requirement alone. No
// requirement when its label is empty.
#let verdict(value) = {
  let own = value.passed_label != none

  let outcome = if not own {
    if value.passed { "passed" } else { "failed" }
  } else {
    if value.passed { value.passed_label } else { value.failed_label }
  }
  let requirement = if own { value.requirement } else { "required: " + value.requirement }

  (outcome: outcome, requirement: if value.requirement != "" { requirement })
}

// The outcome of an assessment on its own line, in the alert colour when it failed, the
// requirement under it.
#let check-outcome(value) = {
  if not is-assessment(value) { return [] }

  let (outcome, requirement) = verdict(value)
  let items = (if value.passed { outcome } else { alert(outcome) },)

  if requirement != none { items.push(secondary(requirement)) }

  block(breakable: false, pad(left: space.loose, stacked(items)))
}

#let verdict-of(value) = if is-assessment(value) { verdict(value) }

#let paragraphs(value, path) = {
  rendered(path, "text", "text")
  value.paragraphs.map(paragraph => block(above: 0pt, below: space.snug, prose(paragraph))).join()
}

// A wide value: a table, a text, a plot, or the drawing of its kind. `keyed` has the
// value as its result, its key if there is one, and what its entry sets for drawing it.
#let wide-value(keyed, title, path, within) = {
  let value = keyed.result

  if value.kind == "table" {
    tabular(keyed, path, within)
  } else if value.kind == "text" {
    paragraphs(value, path)
  } else if value.kind == "plot" {
    rendered(path, "plot", "plot")
    picture(value.svg, title)
  } else {
    (drawings.at(drawn-as(value)))((keyed,), path)
  }
}

// The values and assessments of an analytic across keys, with one row per key for the
// value and the outcome of its check.
#let keyed-checks(results, path) = {
  let form = form-of(results.map(keyed => keyed.result))
  let prints = results.map(keyed => printed-of(keyed.result, form: form))

  let row(keyed, printed) = (
    secondary(scalar(keyed.key)),
    if printed == none { failure-text(keyed.result) } else { value-lines(keyed.result, printed) },
    check-outcome(keyed.result),
  )
  let rows = results.zip(prints).map(pair => row(..pair))

  let verdicts = results.map(keyed => verdict-of(keyed.result))

  rendered(path, none, "list", printed: prints.filter(printed => printed != none), verdicts: verdicts)
  kept(table(
    columns: (auto, 1fr, width.check),
    align: (left + top, right + top, left + top),
    stroke: (x, y) => if y > 0 { (top: lines.hairline) },
    inset: (x: cell.across, y: cell.down),
    ..rows.flatten().map(cell-body => block(breakable: false, cell-body)),
  ))
  level-note(form.level)
}

// Every result under its key, one under the other. A key stays on the page of its
// result.
#let keyed-blocks(results, path, within) = {
  let under-key(keyed) = {
    let value = keyed.result
    let key = scalar(keyed.key)

    block(above: 0pt, below: space.tight, sticky: true, secondary(key))

    if is-wide(value) {
      wide-value(keyed, key, path + (keyed.key,), within)
    } else {
      block(breakable: false, value-lines(value, printed-of(value)))
    }
  }

  results.map(under-key).join(v(space.loose, weak: true))
}

// A line for every failed value under a table or chart: what it is, "not computed" and
// with failure_details the exception. Each failure is given with what leads its line.
// A metadata marker records the lines for the tests of the template.
#let failure-lines(failed) = {
  if failed.len() == 0 { return }

  let recorded = failed.map(((lead, failure)) => (
    lead: lead,
    exception: if failure-details { exception-text(failure) },
  ))

  v(space.loose)
  [#metadata(recorded) <failure-lines>]
  stacked(failed.map(((lead, failure)) => failure-text(failure, lead: secondary[#lead:])))
}

#let failures(results) = failure-lines(results.map(keyed => (scalar(keyed.key), keyed.result)))

#let same-headings(results) = {
  let first = results.first().result
  let same(table) = table.headings == first.headings and table.units == first.units

  first.headings.len() > 0 and results.all(keyed => same(keyed.result))
}

#let picture-note(body) = block(above: 0pt, below: space.snug, sticky: true, secondary(body))

// What an entry sets for drawing its values, which every series of the entry carries.
#let drawing-settings(entry) = (arrangement: entry.arrangement, shown_rows: entry.rows)

// The results of an entry by key. Results drawn alike share the drawing of their kind,
// tables of the same headings share a table, and the others are set each under its key.
#let keyed-body(entry, path, within) = {
  let results = results-of(entry).map(keyed => keyed + drawing-settings(entry))

  if results.len() == 0 { return rendered(path, none, "none") + secondary[none] }

  if in-rows(results) { return keyed-checks(results, path) }

  let computed = results.filter(keyed => not is-failure(keyed.result))
  let kinds = computed.map(keyed => kind-of(keyed.result)).dedup()
  let drawn = computed.map(keyed => drawn-as(keyed.result)).dedup()

  if drawn.len() == 1 and drawn.first() != none {
    (drawings.at(drawn.first()))(computed, path)
  } else if kinds == ("table",) and same-headings(computed) {
    stacked-table(computed, path, within)
  } else if kinds == ("table",) {
    picture-note[The headings differ between the keys.]
    keyed-blocks(computed, path, within)
  } else if kinds.len() == 1 {
    keyed-blocks(computed, path, within)
  } else {
    picture-note[The results differ in kind between the keys.]
    keyed-blocks(computed, path, within)
  }

  failures(results.filter(keyed => is-failure(keyed.result)))
}

// A heading and what it captions, padded and closed by a hairline. Without a heading,
// only what it would caption.
#let wide-block(heading, drawn) = (above, below) => block(
  width: 100%,
  above: above,
  below: below,
  inset: (top: space.base, bottom: space.loose),
  stroke: (bottom: lines.hairline),
  {
    if heading != none { block(sticky: true, below: space.snug, heading) }
    drawn
  },
)

// The description of an inline section, in the listing at the place of the section, on
// the page of what follows it.
#let note-block(description) = (above, below) => block(
  width: 100%,
  above: above,
  below: below,
  sticky: true,
  inset: (top: space.base, bottom: space.loose),
  stroke: (bottom: lines.hairline),
  {
    description-block(description)
  },
)

// What a titled wide result is numbered as, by how it is set. What is set as a table,
// also the rows of results by key, is a table, and what is drawn is a figure. A text has
// no number, and neither has a result without a value that can be set. A result whose
// values are set in different ways is numbered as a figure.
#let numbering-of(entry) = {
  let results = if is-keyed(entry) { results-of(entry) } else { ((result: entry.result),) }
  let computed = results.filter(keyed => not is-failure(keyed.result))

  if entry.title == none or computed.len() == 0 { return none }

  let forms = if is-keyed(entry) and in-rows(results) {
    ("table",)
  } else {
    computed.map(keyed => set-as(keyed.result)).dedup()
  }

  if forms == ("text",) { return none }

  if forms == ("table",) { (kind: table, supplement: [Table]) } else { (kind: image, supplement: [Figure]) }
}

// A numbered table or figure: its number and title on one line, then its body.
#let numbered-figure(it) = {
  let number = text(fill: palette.muted)[#it.supplement~#context it.counter.display(it.numbering)]

  block(sticky: true, below: space.tight, chart-title[#number#h(space.snug)#it.caption.body])
  it.body
}

// The body of a numbered table or figure: the description, then the value.
#let figure-body(entry, drawn) = {
  if entry.description != none {
    block(sticky: true, above: space.tight, below: space.snug, secondary(prose(entry.description)))
  }

  drawn
}

// A wide result. A titled table or figure is numbered, with its number before its title;
// a text has its title as a line of its own; a result without a title has no title line.
#let wide-result(item, within) = {
  let entry = item.entry
  let path = item.parent + (entry.name,)

  let drawn = if is-keyed(entry) {
    keyed-body(entry, path, within)
  } else {
    wide-value((result: entry.result) + drawing-settings(entry), entry.title, path, within)
  }
  let numbering = numbering-of(entry)

  if numbering != none {
    let body = figure-body(entry, drawn)
    let numbered = figure(kind: numbering.kind, supplement: numbering.supplement, caption: entry.title, body)

    return wide-block(none, [#numbered #entry-label(path)])
  }

  let heading = captioned(entry, titled: chart-title, named: false)

  if heading == none { return wide-block(none, anchor(path) + drawn) }

  wide-block([#heading #entry-label(path)], drawn)
}

#let is-single(value) = not is-wide(value) and not is-assessment(value)

// How an item is set in a listing: a result by key of single values as a row of a table
// with a column per key, a result with only a title and a value as a figure, any other
// single value as a row, and the note of an inline section on its own.
#let run-form(item) = {
  if "note" in item { return "note" }

  let entry = item.entry

  if is-keyed(entry) {
    let single = results-of(entry).len() > 0 and results-of(entry).all(keyed => is-single(keyed.result))

    return if single { "keyed" } else { "wide" }
  }

  if is-wide(entry.result) { return "wide" }

  let checked = is-assessment(entry.result) or is-failure(entry.result)
  let bare = entry.description == none

  if bare and not checked { "figure" } else { "row" }
}

#let column-keys(item) = if run-form(item) == "keyed" { results-of(item.entry).map(keyed => keyed.key) }

#let leaf-cells(item, checked, form) = {
  let entry = item.entry
  let path = item.parent + (entry.name,)
  let printed = printed-of(entry.result, form: form)

  let cells = (
    block(breakable: false, caption(entry, path, titled: score-title)),
    block(breakable: false, {
      let exception = if is-failure(entry.result) and failure-details { exception-text(entry.result) }

      rendered(path, kind-of(entry.result), "value", printed: printed, verdict: verdict-of(entry.result), exception: exception)

      if printed == none { not-computed } else { value-lines(entry.result, printed) }
    }),
  )

  if checked { cells.push(check-outcome(entry.result)) }

  cells
}

// Rows of single values, the values in one column and printed in one form.
#let value-rows(run, checked) = {
  let columns = if checked { (1fr, width.value, width.check) } else { (1fr, width.value) }
  let form = form-of(run.map(item => item.entry.result))

  table(
    columns: columns,
    stroke: (x: none, top: none, bottom: lines.hairline),
    inset: (x: 0pt, y: space.base),
    align: (left + top, right + top, left + top).slice(0, columns.len()),
    ..run.map(item => leaf-cells(item, checked, form)).flatten(),
  )
  level-note(form.level)
}

#let figure-cell(item) = {
  let entry = item.entry
  let path = item.parent + (entry.name,)
  let printed = printed-of(entry.result)

  block(breakable: false, {
    rendered(path, kind-of(entry.result), "figures", printed: printed)
    [#block(below: space.tight, secondary(label-of(entry))) #entry-label(path)]
    value-lines(entry.result, printed)
  })
}

// The width a figure needs: that of its value, or of its title where that is wider, up
// to `width.figure-title`, beyond which the title wraps.
#let figure-width(item) = {
  let entry = item.entry
  let printed = printed-of(entry.result)

  let title = calc.min(measure(secondary(label-of(entry))).width, width.figure-title)

  calc.max(measure(value-lines(entry.result, printed)).width, title)
}

// The columns of a run of figures, as many as fit the room, each as wide as the widest
// figure in it.
#let figure-columns(widths, room) = {
  let columns(count) = range(count).map(column => {
    calc.max(..range(column, widths.len(), step: count).map(index => widths.at(index)))
  })
  let fits(count) = columns(count).sum() + (count - 1) * space.wide <= room

  let count = range(widths.len(), 1, step: -1).find(fits)

  columns(if count == none { 1 } else { count })
}

// A run of figures, on as many lines as it needs, which stay on one page.
#let figure-lines(run) = layout(available => {
  let columns = figure-columns(run.map(figure-width), available.width)

  kept(block(
    width: 100%,
    inset: (y: space.base),
    stroke: (bottom: lines.hairline),
    grid(
      columns: columns,
      column-gutter: space.wide,
      row-gutter: space.loose,
      ..run.map(figure-cell),
    ),
  ))
})

// The cells of a result by key in a table with a column per key. They are its caption
// and its value for every key, in the form of the table. A wide table repeats the
// caption in every block of columns, so the anchor of the entry is on its first value.
#let keyed-cells(item, form) = {
  let entry = item.entry
  let path = item.parent + (entry.name,)

  let results = results-of(entry)
  let prints = results.map(keyed => printed-of(keyed.result, form: form))

  let value(keyed, printed) = {
    if printed == none { not-computed } else { figures-of(keyed.result, stacked-lines(printed)) }
  }
  let values = results.zip(prints).map(pair => value(..pair))

  let marker = rendered(path, none, "table", printed: prints.filter(printed => printed != none))
  (captioned(entry, titled: score-title), marker + anchor(path) + values.first()) + values.slice(1)
}

// Results by key of single values as one table, whose values share one form. The failed
// values have a line each under the table, led by the key, and by the result as well
// where the table has more than one.
#let keyed-rows(run) = {
  let keys = column-keys(run.first())
  let form = form-of(run.map(item => results-of(item.entry).map(keyed => keyed.result)).flatten())

  let columns = (1fr,) + keys.map(key => auto)
  let aligns = (left,) + keys.map(key => right)
  let headings = ("",) + keys.map(scalar)

  let lead(entry, keyed) = if run.len() == 1 { scalar(keyed.key) } else { [#label-of(entry), #scalar(keyed.key)] }
  let failed = ()

  for item in run {
    let unset = results-of(item.entry).filter(keyed => is-failure(keyed.result))

    failed += unset.map(keyed => (lead(item.entry, keyed), keyed.result))
  }

  kept(sheet(columns, aligns, headings, run.map(item => keyed-cells(item, form)).flatten()))
  level-note(form.level)
  failure-lines(failed)
}

// Groups the items of a listing into runs. Neighbouring items of the same form and with
// the same keys go into one run. A wide item or a note is a run of its own.
#let runs-of(items) = {
  let runs = ()

  for item in items {
    let kind = run-form(item)
    let last = runs.at(-1, default: none)
    let alike = last != none and last.kind == kind and column-keys(last.items.first()) == column-keys(item)

    if alike and kind not in ("wide", "note") {
      runs.last().items.push(item)
    } else {
      runs.push((kind: kind, items: (item,)))
    }
  }

  runs
}

// The listing of a section. Its items are set in runs, and each wide result and each note
// of an inline section is a block of its own. A run sticks to a wide result that follows
// it, so that a heading and its scores move to the next page together with their chart.
// A note sticks to what follows it.
#let listing(items, within) = {
  let entries = items.filter(item => "entry" in item).map(item => item.entry)
  let checked = entries.any(entry => is-assessment(entry.result))

  let runs = runs-of(items)

  for (index, run) in runs.enumerate() {
    let above = if index == 0 { space.snug } else { 0pt }
    let below = if index == runs.len() - 1 { space.loose } else { 0pt }

    if run.kind == "note" {
      (note-block(run.items.first().note))(above, below)
      continue
    }

    if run.kind == "wide" {
      (wide-result(run.items.first(), within))(above, below)
      continue
    }

    let next = runs.at(index + 1, default: none)
    let listed = if run.kind == "figure" {
      figure-lines(run.items)
    } else if run.kind == "keyed" {
      keyed-rows(run.items)
    } else {
      value-rows(run.items, checked)
    }

    block(width: 100%, above: above, below: below, sticky: next != none and next.kind == "wide", listed)
  }
}

// Sorts the entries of a section into parts, in the order of the outline. Results that
// follow each other are one listing. A headed section and an appendix section are a part each.
// An inline section stands in its place with its own parts, after a note with its
// description.
#let collect(entries, path) = {
  let parts = ()

  for entry in entries {
    let here = path + (entry.name,)
    let layout = layout-of(entry)
    let item = (entry: entry, parent: path)

    let found = if entry.kind == "result" {
      ((form: "listing", items: (item,)),)
    } else if layout == "inline" {
      let note = if entry.description == none { () } else { ((form: "listing", items: ((note: entry.description),)),) }

      note + collect(entry.entries, here)
    } else {
      ((form: layout, item: item),)
    }

    for part in found {
      let last = parts.at(-1, default: none)

      if part.form == "listing" and last != none and last.form == "listing" {
        parts.last().items += part.items
      } else {
        parts.push(part)
      }
    }
  }

  parts
}

#let appendix-line(item) = context {
  let target = entry-label(item.parent + (item.entry.name,))

  block(above: space.base, below: space.base)[
    #item.entry.title: #link(target)[in the appendix from p. #counter(page).at(target).first()]
  ]
}

// Sets the parts of a section in their order: a listing, a headed section with its
// heading and description, or a line that points to the appendix.
#let render(parts, depth, path, numbered) = {
  let headed(item) = {
    let entry = item.entry
    let here = item.parent + (entry.name,)

    if depth == 1 and section-breaks { pagebreak(weak: true) }

    entry-heading(depth, entry.title, here, numbered)
    description-block(entry.description)
    rendered(here, "section", "heading")

    if entry.entries.len() == 0 {
      block(width: 100%, above: 0pt, below: space.base, secondary[no entries])
    } else {
      render(collect(entry.entries, here), depth + 1, here, numbered)
    }
  }

  for part in parts {
    if part.form == "listing" {
      listing(part.items, path)
    } else if part.form == "appendix" {
      appendix-line(part.item)
    } else {
      headed(part.item)
    }
  }
}

// The sections set as an appendix, in report order, each with its parent path. An
// appendix section inside an appendix section follows it.
#let appendix-sections(entries, path) = {
  let found = ()

  for entry in entries.filter(entry => entry.kind == "section") {
    let here = path + (entry.name,)

    if layout-of(entry) == "appendix" {
      found.push((entry: entry, parent: path))
    }

    found += appendix-sections(entry.entries, here)
  }

  found
}

// The appendix, with each appendix section under a heading with the breadcrumb of its
// path, followed by its entries.
#let appendix(sections) = {
  if sections.len() == 0 { return }

  pagebreak(weak: true)
  heading(level: 1, numbering: none)[Appendix]

  for item in sections {
    let entry = item.entry
    let here = item.parent + (entry.name,)

    [#heading(level: 2, numbering: none, breadcrumb(here)) #entry-label(here)]
    description-block(entry.description)
    rendered(here, "section", "heading")

    if entry.entries.len() == 0 {
      block(width: 100%, above: 0pt, below: space.base, secondary[no entries])
    } else {
      render(collect(entry.entries, here), 3, here, false)
    }
  }
}
