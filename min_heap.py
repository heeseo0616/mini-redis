"""Array-backed minimum heap without heapq or built-in priority queues."""


class MinHeap:
    """Maintain the minimum element at index zero, including tuple elements."""

    def __init__(self):
        self._items = []

    def push(self, item):
        """Append an item and restore the heap property in O(log n)."""
        self._items.append(item)
        self._heapify_up(len(self._items) - 1)

    def pop(self):
        """Remove and return the minimum in O(log n), or None if empty."""
        if not self._items:
            return None
        minimum = self._items[0]
        last = self._items.pop()
        if self._items:
            self._items[0] = last
            self._heapify_down(0)
        return minimum

    def peek(self):
        """Return the minimum without removing it in O(1)."""
        if not self._items:
            return None
        return self._items[0]

    def size(self):
        return len(self._items)

    def _heapify_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if self._items[parent] <= self._items[index]:
                break
            self._items[parent], self._items[index] = self._items[index], self._items[parent]
            index = parent

    def _heapify_down(self, index):
        length = len(self._items)
        while True:
            smallest = index
            left = index * 2 + 1
            right = index * 2 + 2
            if left < length and self._items[left] < self._items[smallest]:
                smallest = left
            if right < length and self._items[right] < self._items[smallest]:
                smallest = right
            if smallest == index:
                break
            self._items[index], self._items[smallest] = self._items[smallest], self._items[index]
            index = smallest
