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
