"""A binary min-heap written from scratch, and a top-k selector built on it.

Used to rank the busiest pickup zones and the most frequent routes without
sorting every group: we only keep the k best items seen so far.
"""
from .merge_sort import merge_sort


class MinHeap:
    """Binary min-heap stored in a list; each entry is a (priority, item) pair."""

    def __init__(self):
        self._data = []

    def __len__(self):
        return len(self._data)

    def peek(self):
        """Return the smallest (priority, item) pair without removing it."""
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, priority, item):
        """Insert an item and move it up until the heap order holds. O(log n)."""
        self._data.append((priority, item))
        self._sift_up(len(self._data) - 1)

    def pop(self):
        """Remove and return the smallest (priority, item) pair. O(log n)."""
        if not self._data:
            raise IndexError("pop from empty heap")
        last = self._data.pop()
        if not self._data:
            return last
        smallest = self._data[0]
        self._data[0] = last
        self._sift_down(0)
        return smallest

    def replace_top(self, priority, item):
        """Pop the smallest entry and push a new one in a single O(log n) step."""
        smallest = self._data[0]
        self._data[0] = (priority, item)
        self._sift_down(0)
        return smallest

    def _sift_up(self, index):
        data = self._data
        while index > 0:
            parent = (index - 1) // 2
            if data[index][0] < data[parent][0]:
                data[index], data[parent] = data[parent], data[index]
                index = parent
            else:
                break

    def _sift_down(self, index):
        data = self._data
        size = len(data)
        while True:
            left = 2 * index + 1
            right = left + 1
            smallest = index
            if left < size and data[left][0] < data[smallest][0]:
                smallest = left
            if right < size and data[right][0] < data[smallest][0]:
                smallest = right
            if smallest == index:
                return
            data[index], data[smallest] = data[smallest], data[index]
            index = smallest


def top_k(items, k, key):
    """Return the k items with the largest key, largest first.

    Keeps a min-heap of size k: the root is the weakest of the current top k,
    so each new item only has to beat the root. Time O(n log k), space O(k).
    """
    if k <= 0:
        return []
    heap = MinHeap()
    for item in items:
        score = key(item)
        if len(heap) < k:
            heap.push(score, item)
        elif score > heap.peek()[0]:
            heap.replace_top(score, item)
    best = []
    while len(heap):
        best.append(heap.pop()[1])
    return merge_sort(best, key=key, reverse=True)
