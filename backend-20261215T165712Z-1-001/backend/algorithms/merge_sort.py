"""Stable merge sort written from scratch (no sorted() / list.sort())."""


def merge_sort(items, key=lambda x: x, reverse=False):
    """Return a new list sorted by key. Stable; O(n log n) time, O(n) space."""
    items = list(items)
    if len(items) <= 1:
        return items
    keys = [key(item) for item in items]
    order = _sort_indices(list(range(len(items))), keys, reverse)
    return [items[i] for i in order]


def _sort_indices(indices, keys, reverse):
    if len(indices) <= 1:
        return indices
    middle = len(indices) // 2
    left = _sort_indices(indices[:middle], keys, reverse)
    right = _sort_indices(indices[middle:], keys, reverse)
    return _merge(left, right, keys, reverse)


def _merge(left, right, keys, reverse):
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        a, b = keys[left[i]], keys[right[j]]
        # Taking from the left on ties keeps the sort stable
        take_left = a >= b if reverse else a <= b
        if take_left:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    while i < len(left):
        merged.append(left[i])
        i += 1
    while j < len(right):
        merged.append(right[j])
        j += 1
    return merged
