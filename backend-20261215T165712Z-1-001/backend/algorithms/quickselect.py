"""Quickselect for percentiles, and IQR outlier bounds built on top of it.

Finding a median or quartile by fully sorting costs O(n log n); quickselect
only partitions the side that contains the wanted rank, O(n) on average.
"""
import random


def quickselect(values, k):
    """Return the k-th smallest value (0-based) of a list. Average O(n) time.

    Works on a copy, partitions in place (three-way, so repeated values such
    as many identical speeds do not slow it down) and loops instead of
    recursing so large inputs cannot overflow the call stack.
    """
    if not values:
        raise ValueError("quickselect on empty list")
    if k < 0 or k >= len(values):
        raise IndexError("k out of range")
    data = list(values)
    low, high = 0, len(data) - 1
    while True:
        if low == high:
            return data[low]
        pivot = _median_of_three(data, low, high)
        lt, gt = _three_way_partition(data, low, high, pivot)
        if k < lt:
            high = lt - 1
        elif k > gt:
            low = gt + 1
        else:
            return pivot


def _median_of_three(data, low, high):
    """Median of three randomly chosen values in data[low..high].

    Random positions matter: values read from an index arrive already sorted,
    and fixed positions (first, middle, last) then make poor pivots after the
    partition reshuffles the data, degrading towards O(n^2).
    """
    a = data[random.randint(low, high)]
    b = data[random.randint(low, high)]
    c = data[random.randint(low, high)]
    if a > b:
        a, b = b, a
    if b > c:
        b = c
    if a > b:
        b = a
    return b


def _three_way_partition(data, low, high, pivot):
    """Rearrange data[low..high] into < pivot | == pivot | > pivot.

    Returns (lt, gt): the first and last index of the == pivot block.
    """
    lt, i, gt = low, low, high
    while i <= gt:
        if data[i] < pivot:
            data[lt], data[i] = data[i], data[lt]
            lt += 1
            i += 1
        elif data[i] > pivot:
            data[i], data[gt] = data[gt], data[i]
            gt -= 1
        else:
            i += 1
    return lt, gt


def percentile(values, p):
    """Return the p-th percentile (0-100) using the nearest-rank method."""
    if not values:
        raise ValueError("percentile of empty list")
    rank = int(round(p / 100.0 * (len(values) - 1)))
    return quickselect(values, rank)


def iqr_bounds(values, factor=1.5):
    """Return (q1, q3, low_fence, high_fence) for Tukey's IQR outlier rule."""
    q1 = percentile(values, 25)
    q3 = percentile(values, 75)
    spread = q3 - q1
    return q1, q3, q1 - factor * spread, q3 + factor * spread
