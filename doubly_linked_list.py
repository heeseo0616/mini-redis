"""Doubly linked list with direct node references and constant-time updates."""


class Node:
    """A single list node; owner prevents accidentally unlinking foreign nodes."""

    __slots__ = ("data", "prev", "next", "_owner")

    def __init__(self, data):
        self.data = data
        self.prev = None
        self.next = None
        self._owner = None


class DoublyLinkedList:
    """Maintain head, tail and length without searching for a known node."""

    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def size(self):
        return self._size

    def _attach_front(self, node):
        node._owner = self
        node.prev = None
        node.next = self.head
        if self.head is None:
            self.tail = node
        else:
            self.head.prev = node
        self.head = node
        self._size += 1

    def insert_front(self, data):
        """Insert at the front in O(1), returning the new node."""
        node = Node(data)
        self._attach_front(node)
        return node

    def insert_back(self, data):
        """Insert at the back in O(1), returning the new node."""
        node = Node(data)
        node._owner = self
        node.prev = self.tail
        if self.tail is None:
            self.head = node
        else:
            self.tail.next = node
        self.tail = node
        self._size += 1
        return node

    def remove_node(self, node):
        """Unlink a known node in O(1) and return its data."""
        if node is None or node._owner is not self:
            raise ValueError("node does not belong to this list")
        if node.prev is None:
            self.head = node.next
        else:
            node.prev.next = node.next
        if node.next is None:
            self.tail = node.prev
        else:
            node.next.prev = node.prev
        node.prev = None
        node.next = None
        node._owner = None
        self._size -= 1
        return node.data

    def remove_front(self):
        """Remove the first node in O(1), or return None when empty."""
        if self.head is None:
            return None
        return self.remove_node(self.head)

    def remove_back(self):
        """Remove the last node in O(1), or return None when empty."""
        if self.tail is None:
            return None
        return self.remove_node(self.tail)

    def move_to_front(self, node):
        """Move a known node, preserving its identity, in O(1)."""
        if node is None or node._owner is not self:
            raise ValueError("node does not belong to this list")
        if node is not self.head:
            self.remove_node(node)
            self._attach_front(node)
        return node
