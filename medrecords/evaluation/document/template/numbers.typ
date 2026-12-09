// Every number and single value the template prints.

#import "style.typ": *

#let muted(body) = text(fill: palette.muted, body)

#let secondary(body) = text(size: size.small, fill: palette.muted, body)

// The face of the text in a chart, and the same with digits of one width.
#let tiny(body) = text(size: size.tiny, body)

#let tiny-figures(body) = text(size: size.tiny, number-width: "tabular", body)

// A word wider than the given width may break inside.
#let breaking(body, width) = context {
  if measure(body).width <= width { return body }

  let broken(word) = context {
    if measure(word).width > width { word.text.clusters().join(sym.zws) } else { word }
  }

  show regex("\\S+"): broken

  body
}

// A text wrapped to the given width when it is wider.
#let wrapped(body, width, at: left) = {
  if measure(body).width <= width { return body }

  block(width: width, align(at, breaking(body, width)))
}

#let superscripts = (
  "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
  "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "−": "⁻", "-": "⁻",
)

#let superscript(number) = str(number).clusters().map(digit => superscripts.at(digit)).join()

// Digits in groups of three joined by a narrow no-break space, from five digits on.
#let grouped-digits(digits) = {
  if digits.len() < grouped-from { return digits }

  let head = calc.rem(digits.len(), 3)
  let groups = if head == 0 { () } else { (digits.slice(0, head),) }

  for start in range(head, digits.len(), step: 3) {
    groups.push(digits.slice(start, start + 3))
  }

  groups.join("\u{202F}")
}

#let sign-of(number) = if number < 0 { "−" } else { "" }

// An integer with leading zeros to the given number of digits.
#let padded-digits(integer, digits) = "0" * calc.max(0, digits - str(integer).len()) + str(integer)

#let grouped(integer) = sign-of(integer) + grouped-digits(str(calc.abs(int(integer))))

// A number written with exactly the given decimals, its integer part grouped.
#let padded(value, places) = {
  let rounded = calc.round(calc.abs(value), digits: places)
  let digits = str(rounded)
  let (whole, fraction) = if digits.contains(".") { digits.split(".") } else { (digits, "") }

  let sign = if rounded == 0 { "" } else { sign-of(value) }

  if places == 0 { return sign + grouped-digits(whole) }

  sign + grouped-digits(whole) + "." + fraction + "0" * calc.max(0, places - fraction.len())
}

// "1.2 × 10¹²".
#let power-form(value) = {
  let exponent = calc.floor(calc.log(calc.abs(value)))
  let mantissa = calc.round(calc.abs(value) / calc.pow(10.0, exponent), digits: 1)

  if mantissa >= 10 {
    mantissa = mantissa / 10
    exponent += 1
  }

  sign-of(value) + padded(mantissa, 1) + " × 10" + superscript(exponent)
}

#let nearly-zero(value) = if value < 0 { "> −10" + superscript(-12) } else { "< 10" + superscript(-12) }

// Three significant digits with the integer part always in full.
#let significant(value) = {
  let magnitude = calc.abs(value)

  if magnitude == 0 { return "0" }

  if magnitude >= power-from { return power-form(value) }

  if magnitude < power-below { return nearly-zero(value) }

  let exponent = calc.floor(calc.log(magnitude))
  let places = calc.max(0, significant-digits - exponent - 1)

  if calc.round(magnitude, digits: places) >= calc.pow(10.0, exponent + 1) {
    places = calc.max(0, places - 1)
  }

  padded(value, places)
}

// "< 0.001" for a number that is not zero but would print as zero.
#let number(value, places) = {
  let magnitude = calc.abs(value)

  if magnitude >= power-from { return power-form(value) }

  if magnitude != 0 and calc.round(magnitude, digits: places) == 0 {
    return (if value < 0 { "> −" } else { "< " }) + padded(calc.pow(10.0, -places), places)
  }

  padded(value, places)
}

// The shortest exact form of a number, its integer part grouped: its digits, or a
// power of ten for a magnitude that does not print them.
#let shortest(value) = {
  if type(value) == int { return grouped(value) }

  let magnitude = calc.abs(value)
  let plain = magnitude == 0 or (power-below <= magnitude and magnitude < power-from)

  if not plain { return power-form(value) }

  let digits = str(magnitude)
  let (whole, fraction) = if digits.contains(".") { digits.split(".") } else { (digits, none) }

  sign-of(value) + grouped-digits(whole) + if fraction == none { "" } else { "." + fraction }
}

#let unit-suffixes = (share: "%", points: " pp")

#let unit-for(magnitude) = {
  if magnitude < 1 { return "ms" }
  if magnitude < seconds-per.minute { return "s" }
  if magnitude < seconds-per.hour { return "min" }
  if magnitude < seconds-per.day { return "h" }

  "d"
}

#let per-unit = (ms: 0.001, s: 1, min: seconds-per.minute, h: seconds-per.hour, d: seconds-per.day)

#let seconds(duration, unit: auto) = {
  let sign = if duration < 0 { "−" } else { "" }
  let magnitude = calc.abs(duration)

  let first = unit-for(magnitude)
  let rounded = calc.round(magnitude / per-unit.at(first), digits: 1) * per-unit.at(first)
  let chosen = if unit == auto { unit-for(rounded) } else { unit }

  let scaled = magnitude / per-unit.at(chosen)

  if magnitude != 0 and scaled < 0.05 { return sign + "< 0.1 " + chosen }

  sign + padded(scaled, 1) + " " + chosen
}

#let datetime-of(value) = datetime(
  year: value.year,
  month: value.month,
  day: value.day,
  hour: value.hour,
  minute: value.minute,
  second: value.second,
)

// " UTC", " +05:30", or nothing for a datetime without an offset.
#let offset-text(offset) = {
  if offset == none { return "" }
  if offset == 0 { return " UTC" }

  let magnitude = calc.abs(offset)
  let hours = calc.quo(magnitude, seconds-per.hour)
  let minutes = calc.quo(calc.rem(magnitude, seconds-per.hour), seconds-per.minute)
  let seconds = calc.rem(magnitude, seconds-per.minute)
  let parts = (hours, minutes)

  if seconds != 0 { parts.push(seconds) }

  " " + (if offset < 0 { "−" } else { "+" }) + parts.map(part => padded-digits(part, 2)).join(":")
}

// "2026-10-24 10:00 UTC".
#let moment(value) = {
  let minute = datetime-of(value).display("[year]-[month]-[day] [hour]:[minute]")

  minute + offset-text(value.offset)
}

// "24 October 2026".
#let day-of(value) = datetime-of(value).display("[day padding:none] [month repr:long] [year]")

#let kind-of(value) = if type(value) == dictionary { value.at("kind", default: none) }

#let is-duration(value) = kind-of(value) == "timedelta"

#let duration-seconds(value) = (
  value.days * seconds-per.day + value.seconds + value.microseconds * seconds-per.microsecond
)

#let duration-unit(values) = {
  let durations = values.filter(is-duration)

  if durations.len() == 0 { return auto }

  unit-for(calc.max(..durations.map(value => calc.abs(duration-seconds(value)))))
}

#let numeric(value) = type(value) in (int, float) or kind-of(value) in ("timedelta", "float", "measurement")

#let plain-of(value) = if kind-of(value) == "assessment" { value.value } else { value }

#let is-whole(value) = type(value) == float and calc.abs(value) < power-from and calc.fract(value) == 0

#let unit-name(unit) = if unit == none { "plain" } else { unit }

// A number in the shape of a measurement, none for a value without decimals. An
// integer prints exactly, so it takes decimals only in a unit.
#let quantity(value, unit) = {
  if kind-of(value) == "measurement" { return value }

  if kind-of(value) == "assessment" { return quantity(value.value, value.unit) }

  let takes-decimals = type(value) == float or (type(value) == int and unit != none)

  if takes-decimals { (value: value, lower: none, upper: none, unit: unit) }
}

// The fewest decimals, starting from those of the unit, at which no interval prints two
// equal ends and no number other than zero prints as zero. A number too small to show
// even at the most decimals prints as less than the smallest step and is left out of
// the count. Plain whole numbers that are not measurements take no decimals.
#let places(quantities, unit) = {
  let same-unit = quantities.filter(quantity => quantity.unit == unit)

  let unmeasured-whole(quantity) = kind-of(quantity) != "measurement" and is-whole(quantity.value)

  if unit == none and same-unit.len() > 0 and same-unit.all(unmeasured-whole) { return 0 }

  let finite(number) = type(number) in (int, float)
  let scaled(number) = if unit == none { number } else { number * 100 }

  let numbers = same-unit
    .map(quantity => (quantity.value, quantity.lower, quantity.upper))
    .flatten()
    .filter(finite)
    .map(scaled)

  let intervals = same-unit
    .filter(quantity => finite(quantity.lower) and finite(quantity.upper) and quantity.lower != quantity.upper)
    .map(quantity => (scaled(quantity.lower), scaled(quantity.upper)))

  let shows(number, count) = number == 0 or calc.round(number, digits: count) != 0
  let separates(interval, count) = calc.round(interval.first(), digits: count) != calc.round(interval.last(), digits: count)

  let least = if unit == none { decimals } else { percent-decimals }
  let most = least + extra-decimals

  let showing = numbers.filter(number => shows(number, most))
  let separated = intervals.filter(interval => separates(interval, most))
  let enough(count) = showing.all(number => shows(number, count)) and separated.all(interval => separates(interval, count))

  range(least, most + 1).find(enough)
}

// The confidence level of the intervals among values printed together, when there are at
// least two and all have the same level, so that it is said once for them; none
// otherwise.
#let shared-level(values) = {
  let bounded(value) = kind-of(value) == "measurement" and (value.lower != none or value.upper != none)
  let levels = values.filter(bounded).map(value => value.confidence)

  if levels.len() > 1 and levels.dedup().len() == 1 { levels.first() }
}

// The shared form of values printed together, with the unit of their durations, for
// each unit the decimals of their numbers, and the confidence level their intervals
// share.
#let form-of(values, unit: none) = {
  let quantities = values.map(value => quantity(value, unit)).filter(quantity => quantity != none)
  let units = (none,) + unit-suffixes.keys()
  let by-unit = units.map(unit => (unit-name(unit), places(quantities, unit)))

  (duration: duration-unit(values.map(plain-of)), places: by-unit.to-dict(), level: shared-level(values))
}

#let non-finite(value) = {
  if value.value == "nan" { "undefined" } else if value.value == "inf" { "infinity" } else { "minus infinity" }
}

// A single value: "none", "yes" or "no", a number, a date, a duration.
#let scalar(value, form: auto, empty: none) = {
  let form = if form == auto { form-of((value,)) } else { form }

  if value == none {
    if empty == none { muted[none] } else { empty }
  } else if type(value) == bool {
    if value { "yes" } else { "no" }
  } else if type(value) == int {
    grouped(value)
  } else if type(value) == float {
    number(value, form.places.plain)
  } else if kind-of(value) == "timedelta" {
    seconds(duration-seconds(value), unit: form.duration)
  } else if kind-of(value) == "datetime" {
    let instant = datetime-of(value)
    let midnight = value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0
    let fraction = if value.microsecond == 0 { "" } else { "." + padded-digits(value.microsecond, 6) }

    if midnight and value.offset == none {
      instant.display("[year]-[month]-[day]")
    } else {
      instant.display("[year]-[month]-[day] [hour]:[minute]:[second]") + fraction + offset-text(value.offset)
    }
  } else if kind-of(value) == "float" {
    non-finite(value)
  } else {
    str(value)
  }
}

// A parameter or summary value in its shortest exact form; lists joined by commas.
#let detail(value) = {
  let exact(item) = if type(item) in (int, float) { shortest(item) } else { scalar(item) }

  if type(value) == array {
    if value.len() == 0 { muted[none] } else { value.map(exact).join(", ") }
  } else {
    exact(value)
  }
}

// A category of counts: "missing" for a null value.
#let category(value) = {
  if value == none { muted(text(style: "italic")[missing]) } else { scalar(value) }
}

// A share or points in percent.
#let in-unit(value, unit, form: auto, empty: none) = {
  let plain = unit == none or type(value) not in (int, float)

  if plain { return scalar(value, form: form, empty: empty) }

  let form = if form == auto { form-of((value,), unit: unit) } else { form }

  number(value * 100, form.places.at(unit)) + unit-suffixes.at(unit)
}

// "0.2 to 0.8", or the one bound: "0.2 or more", "0.8 or less".
#let interval-of(lower, upper) = {
  if lower != none and upper != none { return lower + " to " + upper }

  if lower != none { return lower + " or more" }

  if upper != none { upper + " or less" }
}

// "95%", "97.5%".
#let level-of(confidence) = shortest(calc.round(confidence * 100, digits: 10)) + "%"

// "0.5", "0.2 to 0.8", "95% CI 0.2 to 0.8", "112 of 100 000", "p = 0.003". An interval
// names its level unless the form says it for every interval printed with it.
#let measured(value, form: auto) = {
  let form = if form == auto { form-of((value,)) } else { form }
  let printed(number) = if number != none { in-unit(number, value.unit, form: form) }

  let interval = interval-of(printed(value.lower), printed(value.upper))
  let own-level = interval != none and value.confidence not in (none, form.level)

  let counts = if value.count != none { grouped(value.count) + " of " + grouped(value.total) }
  let p = if value.p_value != none { scalar(value.p_value) }
  let tested = if p != none { if p.starts-with("<") { "p " + p } else { "p = " + p } }

  (
    estimate: printed(value.value),
    interval: if own-level { level-of(value.confidence) + " CI " + interval } else { interval },
    counts: counts,
    p: tested,
  )
}

// "The intervals are 95% confidence intervals.", under values whose intervals share the
// level, which they then print without it.
#let level-note(level) = {
  if level != none {
    block(above: space.tight, below: 0pt, secondary[The intervals are #level-of(level) confidence intervals.])
  }
}

// The lines a value prints, which are the parts of a measurement or else the value.
#let lines-of(value, unit: none, form: auto, empty: none) = {
  if kind-of(value) == "measurement" {
    return measured(value, form: form).values().filter(piece => piece != none)
  }

  if kind-of(value) == "assessment" { return (in-unit(value.value, value.unit, form: form),) }

  (in-unit(value, unit, form: form, empty: empty),)
}

#let noun-of(label) = if label == none { "values" } else { label }

// The counted noun for one value: the plural without its final "s".
#let noun-for(number, noun) = if number == 1 and noun.ends-with("s") { noun.slice(0, -1) } else { noun }

// "2815 intervals", "1 interval".
#let amount(number, noun) = grouped(number) + " " + noun-for(number, noun)
