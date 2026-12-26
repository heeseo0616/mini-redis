"""Separate-chaining hash map built from a bucket array and linked lists."""

from doubly_linked_list import DoublyLinkedList


class _Pair:
    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


class HashMap:
    """Map string keys to arbitrary values without dict or set."""

    def __init__(self, capacity=8):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        self._buckets = [DoublyLinkedList() for _ in range(capacity)]
        self._size = 0

    @staticmethod
    def _hash(key):
        """Compute a polynomial rolling hash over the Unicode code points."""
        result = 0
        for char in key:
            result = (result * 31 + ord(char)) & 0xFFFFFFFFFFFFFFFF
        return result

    def _index(self, key):
        return self._hash(key) % len(self._buckets)

    def _find_node(self, bucket, key):
        node = bucket.head
        while node is not None:
            if node.data.key == key:
                return node
            node = node.next
        return None

    def put(self, key, value):
        """Update or insert a key; rehash when the load factor exceeds 0.75."""
        bucket = self._buckets[self._index(key)]
        node = self._find_node(bucket, key)
        if node is not None:
            node.data.value = value
            return
        bucket.insert_back(_Pair(key, value))
        self._size += 1
        if self._size * 4 > len(self._buckets) * 3:
            self._resize()

    def _resize(self):
        """Double the number of buckets and recompute every key's index."""
        old_buckets = self._buckets
        self._buckets = [DoublyLinkedList() for _ in range(len(old_buckets) * 2)]
        for bucket in old_buckets:
            node = bucket.head
            while node is not None:
                pair = node.data
                self._buckets[self._index(pair.key)].insert_back(pair)
                node = node.next

    def get(self, key):
        """Return the stored value, or None if the key is absent."""
        bucket = self._buckets[self._index(key)]
        node = self._find_node(bucket, key)
        return None if node is None else node.data.value

    def remove(self, key):
        """Remove a key and return its old value, or None if absent."""
        bucket = self._buckets[self._index(key)]
        node = self._find_node(bucket, key)
        if node is None:
            return None
        self._size -= 1
        return bucket.remove_node(node).value

    def contains(self, key):
        """Test key existence independently of the stored value."""
        return self._find_node(self._buckets[self._index(key)], key) is not None

    def keys(self):
        """Return all keys in unspecified order."""
        result = []
        for bucket in self._buckets:
            node = bucket.head
            while node is not None:
                result.append(node.data.key)
                node = node.next
        return result

    def size(self):
        return self._size
