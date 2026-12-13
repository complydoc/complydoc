"""Find a citation in the original text after cleaning."""

import complydoc as cd

source = "Delivery: " + "\u200b" * 55 + "15 working days."
doc = cd.load(source)
quote = "15 working days."
start = doc.text.index(quote)
left, right = doc.original_span(start, start + len(quote))
assert source[left:right] == quote
print(left, right)  # 65 81
print(doc.removed_spans)  # one invisible run from 10 to 65
