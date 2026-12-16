# Python cheatsheet

## Indexing and slicing: `seq[start:stop:step]`

Works on anything sequence-like: `list`, `tuple`, `str`, `bytes`, `range`.

```python
s = "abcdefgh"
#    01234567      positive indices
#   -8      -1     negative indices count from the end

s[0]      # 'a'   first
s[-1]     # 'h'   last
s[-2]     # 'g'   second to last
s[8]      # IndexError: a single index must exist
```

### Slices: `start` is included, `stop` is not

```python
s[2:5]    # 'cde'   indices 2, 3, 4
s[:3]     # 'abc'   from the start; the first 3
s[3:]     # 'defgh' from index 3 to the end
s[:]      # 'abcdefgh' a shallow copy
s[:-2]    # 'abcdef' all but the last 2
s[-3:]    # 'fgh'    the last 3
s[2:100]  # 'cdefgh' slices never raise, they clip
s[5:2]    # ''       start past stop gives empty
```

`len(s[a:b]) == b - a` (when both are in range), and `s[:k] + s[k:] == s` for any `k`.

### Step

```python
s[::2]    # 'aceg'  every 2nd
s[1::2]   # 'bdfh'  every 2nd, starting at 1
s[::-1]   # 'hgfedcba' reversed
s[5:1:-1] # 'fedc'  backwards: start 5, stop before 1
s[::-2]   # 'hfdb'
s[::0]    # ValueError: slice step cannot be zero
```

With a negative step, the defaults flip: an omitted `start` means the end,
an omitted `stop` means "past the beginning".
So `s[-1:0:-1]` is `'hgfedcb'` (it never reaches index 0), but `s[::-1]` includes it.

### Assigning and deleting with slices (mutable sequences only)

```python
a = [0, 1, 2, 3, 4, 5]
a[1:3] = ["x", "y", "z"]  # [0, 'x', 'y', 'z', 3, 4, 5]  length can change
a[::2] = [9, 9, 9, 9]     # an extended slice needs the exact same length
del a[:2]                 # remove the first two
del a[::2]                # remove every other item
a[:] = []                 # empty in place (other references see it)
a[len(a):] = [7, 8]       # same as a.extend([7, 8])
```

### Slice objects

```python
first_three = slice(None, 3)   # same as [:3]
s[first_three]                 # 'abc'
slice(1, 10, 2).indices(5)     # (1, 5, 2): clipped to a length of 5
```

### Unpacking with `*`, the cousin of slicing

```python
first, *rest = [1, 2, 3, 4]    # 1, [2, 3, 4]
*init, last = [1, 2, 3, 4]     # [1, 2, 3], 4
head, *_, tail = "abcde"       # 'a', 'e'
```

### Common idioms

```python
xs[-1]            # last item
xs[:n]            # first n (fine even if len(xs) < n)
xs[-n:]           # last n (careful: xs[-0:] is the whole list)
xs[::-1]          # reversed copy (reversed(xs) is a lazy iterator)
s == s[::-1]      # palindrome check
pairs = list(zip(xs, xs[1:]))  # neighbours: (x0, x1), (x1, x2), ...
```

### Gotchas

- A slice is a **copy** for `list`, `str`, and `tuple`. Changing it doesn't change the original.
  NumPy is the exception: there a slice is a view.
- The copy is **shallow**: `[[0]] * 3` and `grid[:]` still share the inner lists.
- `xs[-n:]` with `n == 0` gives the whole list, not an empty one.
- Indexing a `dict` with `[]` is a key lookup, not a position, and slicing a dict is a `TypeError`.

## Pydantic: `ConfigDict(extra="forbid")`

Rejects any field the model doesn't declare, instead of silently dropping it.

```python
from pydantic import BaseModel, ConfigDict

class Zone(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    max_drones: int = 1

Zone(name="a", max_drones=2)   # fine
Zone(name="a", max_dornes=2)   # ValidationError: Extra inputs are not permitted
```

| `extra=` | Unknown field is… |
|---|---|
| `"ignore"` (default) | dropped silently: the typo above would leave `max_drones=1` |
| `"forbid"` | an error |
| `"allow"` | kept and stored on the object |

Pydantic dataclasses take it as an argument:

```python
from pydantic import ConfigDict
from pydantic.dataclasses import dataclass

@dataclass(config=ConfigDict(extra="forbid"))
class Zone:
    name: str
    max_drones: int = 1
```

Use it in parsers, where a misspelled attribute should be an error,
not a map that quietly falls back to the default.

## printf-style `%` formatting

The old way of building strings, still used by `logging`:
`"text %d more %s" % (a, b)` fills each `%…` placeholder with the next value, in order.

```python
"line %d: %s %r" % (4, "hub", "roof1")   # "line 4: hub 'roof1'"
```

### Which `%` prints what

| Placeholder | Takes | Prints | Example | Result |
|---|---|---|---|---|
| `%s` | anything | `str(x)`: the readable form | `"%s" % "hub"` | `hub` |
| `%r` | anything | `repr(x)`: the debug form, strings get quotes | `"%r" % "hub"` | `'hub'` |
| `%d`, `%i` | a number | whole number, decimals cut off | `"%d" % 3.9` | `3` |
| `%f` | a number | decimal, 6 places by default | `"%f" % 3.14159` | `3.141590` |
| `%e` | a number | scientific notation | `"%e" % 12345.678` | `1.234568e+04` |
| `%g` | a number | `%f` or `%e`, whichever is shorter | `"%g" % 100.0` | `100` |
| `%x`, `%X` | an int | hexadecimal, lower / upper case | `"%x" % 255` | `ff` |
| `%o` | an int | octal | `"%o" % 8` | `10` |
| `%c` | an int or 1 char | one character | `"%c" % 65` | `A` |
| `%%` | nothing | a literal `%` | `"100%%" % ()` | `100%` |

`%s` works for everything, so it's the safe default.
`%r` is the one for names in logs: the quotes show stray spaces and empty strings (`''`).
`%d` refuses anything that isn't a number:

```python
"capacity %d" % "unlimited"   # TypeError: %d format: a real number is required, not str
"capacity %s" % "unlimited"   # 'capacity unlimited'
"capacity %s" % 3             # 'capacity 3'
```

That's why the parser's zone line uses `capacity %s`:
the value is either a number or the word `unlimited`.

### Width, alignment and precision

Between the `%` and the letter: `%[flags][width][.precision]letter`.

```python
"[%5d]" % 42           # '[   42]'      width 5, right-aligned
"[%-5d]" % 42          # '[42   ]'      - aligns left
"[%05d]" % 42          # '[00042]'      0 pads with zeros
"[%+d]" % 42           # '[+42]'        + always shows the sign
"[%.2f]" % 3.14159     # '[3.14]'       2 decimal places
"[%8.3f]" % 3.14159    # '[   3.142]'   width 8, 3 decimals
"[%.3s]" % "abcdef"    # '[abc]'        for strings, precision cuts
"[%-10s]" % "hub"      # '[hub       ]' columns of names
"[%*d]" % (5, 42)      # '[   42]'      * takes the width from the values
```

### Named placeholders

Take values from a dict instead of a tuple:

```python
"%(name)s at %(x)d" % {"name": "a", "x": 1}   # 'a at 1'
```

### In `logging`: pass the values, don't format them yourself

```python
logger.debug("line %d: %r", line_nbr, name)    # lazy
logger.debug(f"line {line_nbr}: {name!r}")     # always builds the string
```

`logging` only fills in the placeholders if the message is actually shown.
With the f-string, the string is built even when debug output is off.
So for messages that print often, or that are slow to build, pass the values as arguments.

### Gotchas

- The number of values must match the number of placeholders:
  `"%s %s" % ("a",)` raises "not enough arguments",
  `"%s" % (1, 2)` raises "not all arguments converted".
- A single tuple as the value has to be wrapped: `"%s" % ((1, 2),)` gives `'(1, 2)'`.
- `%d` also takes `bool`, because `bool` is an `int`: `"%d" % True` is `'1'`.
- In `logging`, a wrong placeholder doesn't crash the program:
  it prints `--- Logging error ---` with a traceback to stderr and carries on,
  so it's easy to miss until that line actually runs.
- New code outside `logging` usually uses f-strings, where the same codes go after a colon:
  `f"{x:5d}"`, `f"{pi:.2f}"`, `f"{name!r}"`.
