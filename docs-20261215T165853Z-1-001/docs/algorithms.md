# Hand-written algorithms

All three live in `backend/algorithms/` and use no `sorted()`, `list.sort()`,
`heapq`, `Counter`, `statistics` or pandas sorting. Tests: `tests/test_algorithms.py`.

## 1. Min-heap and top-k (`heap.py`)

**Problem.** Rank the busiest pickup zones and the most frequent zone-to-zone
routes. There can be tens of thousands of routes, but the dashboard only shows
the top 10, so fully sorting every group is wasted work.

**Approach.** Keep a min-heap of at most k items. Its root is the weakest of
the current top k, so each new group only has to beat the root.

```
function TOP_K(items, k, key):
    heap ← empty min-heap
    for item in items:
        if size(heap) < k:
            PUSH(heap, key(item), item)
        else if key(item) > PEEK(heap).priority:
            REPLACE_TOP(heap, key(item), item)     # pop root + push, one sift-down
    result ← pop every item from heap               # comes out smallest first
    return MERGE_SORT(result, key, descending)
```

**Complexity.** Time O(n log k): each of n items costs at most one O(log k)
sift. Space O(k). With k = 10 and n = 50 000 routes that is ~50 000 × 3.3
comparisons instead of ~50 000 × 15.6 for a full sort. The same function ranks
the *slowest* zones by using the negative speed as the key.

## 2. Merge sort (`merge_sort.py`)

Stable O(n log n) sort used to order the heap output and the data-quality
reasons. Stability matters: trips with equal counts keep their original order.

```
function MERGE_SORT(items):
    if length(items) ≤ 1: return items
    left  ← MERGE_SORT(first half)
    right ← MERGE_SORT(second half)
    return MERGE(left, right)        # take from left on ties → stable
```

Time O(n log n), space O(n).

## 3. Quickselect, percentiles and the IQR rule (`quickselect.py`)

**Problem.** Taxi speeds are skewed with extreme values, so averages mislead.
We need medians and quartiles (a) during cleaning, to flag suspicious speeds
outside Q1 − 3·IQR … Q3 + 3·IQR over ~1.4 M trips, and (b) in the API, for the
speed-spread chart (10th, 25th, 50th, 75th, 90th percentiles per period).

**Approach.** Quickselect finds the k-th smallest value without sorting: it
partitions around a pivot and continues only in the side that holds rank k.
A three-way partition (< pivot, = pivot, > pivot) keeps it fast with the many
repeated speed values, and the pivot is the median of three *random* elements.
Fixed positions (first, middle, last) degraded badly on input that SQLite
returns already sorted from an index: 3 s for one chart. Random pivots fixed it
(0.28 s for five percentiles of 200 000 sorted values).

```
function QUICKSELECT(values, k):
    data ← copy(values); low ← 0; high ← n − 1
    loop:
        if low = high: return data[low]
        pivot ← median of 3 random elements in data[low..high]
        (lt, gt) ← THREE_WAY_PARTITION(data, low, high, pivot)
        if k < lt:      high ← lt − 1
        else if k > gt: low  ← gt + 1
        else:           return pivot

function IQR_BOUNDS(values, factor):
    q1 ← QUICKSELECT(values, round(0.25·(n−1)))
    q3 ← QUICKSELECT(values, round(0.75·(n−1)))
    return q1 − factor·(q3 − q1), q3 + factor·(q3 − q1)
```

**Complexity.** Average O(n) time per percentile (n + n/2 + n/4 + … ≈ 2n),
worst case O(n²) made very unlikely by random pivots. Space O(n) for the copy,
O(1) extra; iterative, so no recursion-depth limit on 1.4 M values.
