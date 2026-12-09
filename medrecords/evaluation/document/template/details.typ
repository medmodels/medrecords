// The run details page, printed only with run_details.

#import "style.typ": *
#import "numbers.typ": *
#import "tables.typ": deflist, numeric-cell, sheet
#import "anchors.typ": rendered

#let outcome-of(run) = if run.failure == none { "completed" } else { "failed" }

// What a run of a step is listed as: the analytic, and the keys it was computed under.
#let run-name(step, run) = {
  let keys = run.keys.map(scalar)

  if keys.len() == 0 { step.analytic } else { [#step.analytic: #keys.join(", ")] }
}

// Every run of every step as (step, outcome, seconds), in the order of the report.
#let timings(steps) = {
  steps.map(step => step.runs.map(run => (run-name(step, run), outcome-of(run), run.duration))).sum(default: ())
}

// A parameter as recorded: a text that runs over several lines set as written, any other
// value in its shortest exact form; a list item by item.
#let recorded(value) = {
  let item(part) = if type(part) == str and part.contains("\n") { raw(part, block: true) } else { detail(part) }
  let multiline = type(value) == array and value.any(part => type(part) == str and part.contains("\n"))

  if multiline { stack(spacing: space.tight, ..value.map(item)) } else { item(value) }
}

// The parameters of a step under the name of its analytic.
#let step-parameters(step) = {
  let items = step.parameters.pairs().map(((name, value)) => (name, recorded(value)))

  rendered((), none, "parameters", analytic: step.analytic, names: step.parameters.keys())
  block(width: 100%, above: space.loose, below: space.tight, sticky: true, strong(step.analytic))
  deflist(items)
}

// The run details page. It lists the start time, the duration and the software of the
// run, then every run of a step with its outcome and duration, slowest first, and the
// parameters of every step that has any, in the order of the report.
#let run-details-page() = {
  let items = timings(report.steps).sorted(key: item => -item.at(2))
  let facts = (
    ("Started", moment(report.started_at)),
    ("Duration", seconds(report.duration)),
    ("Software", "medrecords " + report.medrecords),
  )

  pagebreak(weak: true)
  heading(level: 1, numbering: none)[Run details]
  block(width: 100%, above: space.base, below: space.loose, deflist(facts))

  let rows = (([All steps], [], report.duration),) + items
  let cells = rows.map(((step, outcome, duration)) => (step, outcome, numeric-cell(seconds(duration))))

  sheet((1fr, auto, auto), (left, left, right), ("step", "outcome", "duration"), cells.flatten())

  let configured = report.steps.filter(step => step.parameters.len() > 0)

  if configured.len() > 0 {
    heading(level: 2, numbering: none, outlined: false)[Parameters]
    configured.map(step-parameters).join()
  }
}
