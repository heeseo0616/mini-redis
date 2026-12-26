"""Unit, integration and regression tests for the mandatory requirements."""

import ast
from pathlib import Path
import subprocess
import sys
import unittest

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap
from main import execute, INTEGER_ERROR, OOM_ERROR
from redis_store import NANOSECONDS, RedisStore


class FakeClock:
    """Advance time deterministically without waiting in TTL tests."""

    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += int(seconds * NANOSECONDS)


class LinkedListTests(unittest.TestCase):
    def test_empty(self):
        linked = DoublyLinkedList()
        self.assertIsNone(linked.remove_front())
        self.assertIsNone(linked.remove_back())
        self.assertEqual(linked.size(), 0)

    def test_insert_both_ends(self):
        linked = DoublyLinkedList()
        middle = linked.insert_front("B")
        front = linked.insert_front("A")
        back = linked.insert_back("C")
        self.assertIs(linked.head, front)
        self.assertIs(linked.tail, back)
        self.assertIs(front.next, middle)
        self.assertIs(middle.prev, front)
        self.assertIs(middle.next, back)
        self.assertIs(back.prev, middle)
        self.assertEqual(linked.size(), 3)

    def test_remove_middle_and_endpoints(self):
        linked = DoublyLinkedList()
        a = linked.insert_back("A")
        b = linked.insert_back("B")
        c = linked.insert_back("C")
        self.assertEqual(linked.remove_node(b), "B")
        self.assertIs(a.next, c)
        self.assertIs(c.prev, a)
        self.assertIsNone(b.prev)
        self.assertIsNone(b.next)
        self.assertEqual(linked.remove_front(), "A")
        self.assertIsNone(c.prev)
        self.assertEqual(linked.remove_back(), "C")
        self.assertIsNone(linked.head)
        self.assertIsNone(linked.tail)
        self.assertEqual(linked.size(), 0)

    def test_move_preserves_node_identity(self):
        linked = DoublyLinkedList()
        a = linked.insert_back("A")
        b = linked.insert_back("B")
        c = linked.insert_back("C")
        self.assertIs(linked.move_to_front(c), c)
        self.assertIs(linked.head, c)
        self.assertIs(linked.tail, b)
        self.assertIs(c.next, a)
        self.assertIs(a.prev, c)
        linked.move_to_front(c)
        self.assertEqual(linked.size(), 3)

    def test_foreign_node_rejected(self):
        first, second = DoublyLinkedList(), DoublyLinkedList()
        node = first.insert_front("A")
        with self.assertRaises(ValueError):
            second.remove_node(node)
        with self.assertRaises(ValueError):
            second.move_to_front(node)


class HashMapTests(unittest.TestCase):
    def test_collision_chain(self):
        table = HashMap(8)
        self.assertEqual(table._index("a"), table._index("i"))
        table.put("a", "first")
        table.put("i", "second")
        self.assertEqual(table.get("a"), "first")
        self.assertEqual(table.get("i"), "second")
        self.assertEqual(table.remove("a"), "first")
        self.assertEqual(table.get("i"), "second")
        self.assertFalse(table.contains("a"))

    def test_overwrite_does_not_increase_size(self):
        table = HashMap()
        table.put("a", 1)
        table.put("a", 2)
        self.assertEqual(table.get("a"), 2)
        self.assertEqual(table.size(), 1)

    def test_resize_strictly_above_three_quarters(self):
        table = HashMap(4)
        for i in range(3):
            table.put(str(i), i)
        self.assertEqual(len(table._buckets), 4)
        table.put("3", 3)
        self.assertEqual(len(table._buckets), 8)
        for i in range(4):
            self.assertEqual(table.get(str(i)), i)

    def test_multiple_resizes_and_removals(self):
        table = HashMap(2)
        for i in range(500):
            table.put("key:" + str(i), i * 2)
        self.assertEqual(table.size(), 500)
        for i in range(500):
            self.assertEqual(table.get("key:" + str(i)), i * 2)
        for i in range(0, 500, 2):
            self.assertEqual(table.remove("key:" + str(i)), i * 2)
        self.assertEqual(table.size(), 250)
        self.assertEqual(len(table.keys()), 250)
        for i in range(500):
            self.assertEqual(table.contains("key:" + str(i)), bool(i % 2))

    def test_none_value_and_missing_key(self):
        table = HashMap()
        table.put("한글", None)
        self.assertTrue(table.contains("한글"))
        self.assertIsNone(table.get("한글"))
        self.assertIsNone(table.remove("missing"))
        self.assertEqual(table.size(), 1)


class HeapTests(unittest.TestCase):
    def test_empty_and_single(self):
        heap = MinHeap()
        self.assertIsNone(heap.peek())
        self.assertIsNone(heap.pop())
        heap.push(7)
        self.assertEqual(heap.peek(), 7)
        self.assertEqual(heap.pop(), 7)
        self.assertEqual(heap.size(), 0)

    def test_sorted_pops_with_duplicates(self):
        heap = MinHeap()
        for item in [9, 3, 5, 1, 3, -2, 8, 0]:
            heap.push(item)
        self.assertEqual([heap.pop() for _ in range(8)], [-2, 0, 1, 3, 3, 5, 8, 9])

    def test_expiration_tuples(self):
        heap = MinHeap()
        for item in [(20, "Z"), (10, "B"), (10, "A"), (30, "C")]:
            heap.push(item)
        self.assertEqual(heap.peek(), (10, "A"))
        self.assertEqual(heap.size(), 4)
        self.assertEqual([heap.pop() for _ in range(4)], [(10, "A"), (10, "B"), (20, "Z"), (30, "C")])


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = RedisStore(clock=self.clock)

    def cmd(self, line):
        return execute(self.store, line)

    def test_basic_commands(self):
        self.assertEqual(self.cmd('SET user:1 "Alice Smith"'), "OK")
        self.assertEqual(self.cmd("GET user:1"), '"Alice Smith"')
        self.assertEqual(self.cmd("EXISTS user:1"), "(integer) 1")
        self.assertEqual(self.cmd("DBSIZE"), "(integer) 1")
        self.assertEqual(self.cmd("KEYS"), '1. "user:1"')
        self.assertEqual(self.cmd("DEL user:1"), "(integer) 1")
        self.assertEqual(self.cmd("DEL user:1"), "(integer) 0")
        self.assertEqual(self.cmd("EXISTS user:1"), "(integer) 0")
        self.assertEqual(self.cmd("GET user:1"), "(nil)")
        self.assertEqual(self.cmd("KEYS"), "(empty array)")
        self.assertEqual(self.cmd("DBSIZE"), "(integer) 0")

    def test_utf8_memory_and_overwrites(self):
        self.cmd('SET "키" "가😀"')
        self.assertEqual(self.store.info_memory(), (10, 0, 0))
        self.cmd('SET "키" "x"')
        self.assertEqual(self.store.info_memory(), (4, 0, 0))
        self.cmd('DEL "키"')
        self.assertEqual(self.store.info_memory(), (0, 0, 0))

    def test_empty_key_and_value(self):
        self.assertEqual(self.cmd('SET "" ""'), "OK")
        self.assertEqual(self.cmd('GET ""'), '""')
        self.assertEqual(self.store.info_memory(), (0, 0, 0))
        self.assertEqual(self.cmd("DBSIZE"), "(integer) 1")

    def test_sample_memory_eviction(self):
        self.assertEqual(self.cmd("CONFIG SET maxmemory 30"), "OK")
        for line in ['SET user:1 "Alice"', 'SET user:2 "Bob"', 'SET user:3 "Charlie"']:
            self.assertEqual(self.cmd(line), "OK")
        self.assertEqual(self.cmd("GET user:1"), "(nil)")
        self.assertEqual(self.cmd("INFO memory"), "used_memory:22\nmaxmemory:30\nevicted_keys:1")
        self.assertCountEqual(self.store.keys(), ["user:2", "user:3"])

    def test_get_updates_lru(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("SET b 2")
        self.cmd("GET a")
        self.cmd("SET c 3")
        self.assertEqual(self.cmd("GET b"), "(nil)")
        self.assertEqual(self.cmd("GET a"), '"1"')

    def test_overwrite_updates_lru(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("SET b 2")
        self.cmd("SET a 3")
        self.cmd("SET c 4")
        self.assertEqual(self.cmd("GET b"), "(nil)")
        self.assertEqual(self.cmd("GET a"), '"3"')

    def test_other_commands_do_not_update_lru(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("SET b 2")
        for line in ["EXISTS a", "TTL a", "EXPIRE a 60", "KEYS", "DBSIZE", "INFO memory"]:
            self.cmd(line)
        self.cmd("SET c 3")
        self.assertEqual(self.cmd("GET a"), "(nil)")

    def test_multiple_evictions(self):
        self.cmd("CONFIG SET maxmemory 6")
        for line in ["SET a 1", "SET b 2", "SET c 3", "SET x 12345"]:
            self.assertEqual(self.cmd(line), "OK")
        self.assertEqual(self.store.keys(), ["x"])
        self.assertEqual(self.store.info_memory(), (6, 6, 3))

    def test_failed_oversized_insert_is_atomic(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("SET b 2")
        self.assertEqual(self.cmd("SET big 123"), OOM_ERROR)
        self.assertCountEqual(self.store.keys(), ["a", "b"])
        self.assertEqual(self.store.info_memory(), (4, 4, 0))

    def test_failed_overwrite_preserves_value_ttl_and_lru(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("EXPIRE a 10")
        self.cmd("SET b 2")
        self.assertEqual(self.cmd("SET a 12345"), OOM_ERROR)
        self.assertEqual(self.cmd("TTL a"), "(integer) 10")
        self.assertEqual(self.store._data.get("a").value, "1")
        self.cmd("SET c 3")
        self.assertEqual(self.cmd("GET a"), "(nil)")

    def test_lower_limit_and_unlimited(self):
        self.cmd("SET a 1")
        self.cmd("SET b 2")
        self.cmd("CONFIG SET maxmemory 2")
        self.assertEqual(self.store.info_memory(), (2, 2, 1))
        self.assertEqual(self.store.keys(), ["b"])
        self.cmd("CONFIG SET maxmemory 0")
        self.assertEqual(self.cmd("SET c 123456789"), "OK")
        self.assertEqual(self.store.info_memory(), (12, 0, 1))

    def test_ttl_missing_and_persistent(self):
        self.assertEqual(self.cmd("TTL k"), "(integer) -2")
        self.assertEqual(self.cmd("EXPIRE k 3"), "(integer) 0")
        self.cmd("SET k v")
        self.assertEqual(self.cmd("TTL k"), "(integer) -1")

    def test_ttl_countdown_and_get_expired(self):
        self.cmd("SET k v")
        self.assertEqual(self.cmd("EXPIRE k 3"), "(integer) 1")
        self.clock.advance(0.2)
        self.assertEqual(self.cmd("TTL k"), "(integer) 2")
        self.clock.advance(2.5)
        self.assertEqual(self.cmd("TTL k"), "(integer) 0")
        self.clock.advance(0.3)
        self.assertEqual(self.cmd("GET k"), "(nil)")
        self.assertEqual(self.cmd("TTL k"), "(integer) -2")
        self.assertEqual(self.store.info_memory(), (0, 0, 0))
        self.assertEqual(self.store._lru.size(), 0)

    def test_expiry_without_get(self):
        for key in ["a", "b", "c"]:
            self.cmd("SET " + key + " 1")
            self.cmd("EXPIRE " + key + " 1")
        self.clock.advance(1)
        self.assertEqual(self.cmd("EXISTS a"), "(integer) 0")
        self.assertEqual(self.cmd("DEL b"), "(integer) 0")
        self.assertEqual(self.cmd("DBSIZE"), "(integer) 0")
        self.assertEqual(self.cmd("KEYS"), "(empty array)")
        self.assertEqual(self.store.info_memory(), (0, 0, 0))

    def test_immediate_expiration(self):
        for seconds in [0, -1]:
            self.cmd("SET k v")
            self.assertEqual(self.cmd("EXPIRE k " + str(seconds)), "(integer) 1")
            self.assertEqual(self.cmd("GET k"), "(nil)")
        self.assertEqual(self.store.info_memory(), (0, 0, 0))

    def test_set_resets_ttl(self):
        self.cmd("SET k old")
        self.cmd("EXPIRE k 2")
        self.cmd("SET k new")
        self.assertEqual(self.cmd("TTL k"), "(integer) -1")
        self.clock.advance(2)
        self.assertEqual(self.cmd("GET k"), '"new"')

    def test_reexpire_later_ignores_stale_root(self):
        self.cmd("SET k v")
        self.cmd("EXPIRE k 2")
        self.clock.advance(1)
        self.cmd("EXPIRE k 5")
        self.clock.advance(1)
        self.assertEqual(self.cmd("TTL k"), "(integer) 4")
        self.clock.advance(4)
        self.assertEqual(self.cmd("GET k"), "(nil)")

    def test_reexpire_earlier(self):
        self.cmd("SET k v")
        self.cmd("EXPIRE k 50")
        self.cmd("EXPIRE k 1")
        self.clock.advance(1)
        self.assertEqual(self.cmd("GET k"), "(nil)")
        self.cmd("SET k fresh")
        self.clock.advance(49)
        self.assertEqual(self.cmd("GET k"), '"fresh"')

    def test_stale_ttl_after_del_and_reinsert(self):
        self.cmd("SET k old")
        self.cmd("EXPIRE k 1")
        self.assertEqual(self.cmd("DEL k"), "(integer) 1")
        self.cmd("SET k new")
        self.clock.advance(1)
        self.assertEqual(self.cmd("GET k"), '"new"')
        self.assertEqual(self.store._lru.size(), 1)

    def test_stale_ttl_after_eviction_and_reinsert(self):
        self.cmd("CONFIG SET maxmemory 2")
        self.cmd("SET k a")
        self.cmd("EXPIRE k 2")
        self.cmd("SET b b")
        self.cmd("SET k c")
        self.clock.advance(2)
        self.assertEqual(self.cmd("GET k"), '"c"')
        self.assertEqual(self.store.info_memory(), (2, 2, 2))

    def test_expired_entries_do_not_count_as_evictions(self):
        self.cmd("CONFIG SET maxmemory 4")
        self.cmd("SET a 1")
        self.cmd("EXPIRE a 1")
        self.cmd("SET b 2")
        self.clock.advance(1)
        self.cmd("SET c 3")
        self.assertCountEqual(self.store.keys(), ["b", "c"])
        self.assertEqual(self.store.info_memory(), (4, 4, 0))

    def test_many_keys_keep_lru_links_across_rehash(self):
        for i in range(100):
            self.cmd("SET k" + str(i) + " value")
        self.cmd("GET k0")
        self.assertEqual(self.store._lru.head.data, "k0")
        self.assertEqual(self.store._lru.size(), self.store.dbsize())
        self.cmd("CONFIG SET maxmemory 7")
        self.assertEqual(self.store.keys(), ["k0"])
        self.assertEqual(self.store.info_memory(), (7, 7, 99))

    def test_required_argument_errors(self):
        cases = ["SET k", "GET", "DEL k v", "EXISTS", "DBSIZE x", "KEYS *", "CONFIG SET maxmemory", "INFO", "EXPIRE k", "TTL"]
        for line in cases:
            command = line.split()[0]
            self.assertEqual(self.cmd(line), "(error) ERR wrong number of arguments for '" + command + "' command")

    def test_integer_and_unknown_errors(self):
        for line in ["CONFIG SET maxmemory abc", "CONFIG SET maxmemory -1", "CONFIG SET maxmemory 1_0", "CONFIG SET maxmemory 9223372036854775808", "EXPIRE k 1.5", "EXPIRE k -9223372036854775809"]:
            self.assertEqual(self.cmd(line), INTEGER_ERROR)
        self.assertEqual(self.cmd("HELLO"), "(error) ERR unknown command 'HELLO'")
        self.assertTrue(self.cmd('SET k "unfinished').startswith("(error) ERR"))
        self.assertEqual(self.cmd(""), "")

    def test_case_insensitive_and_quoted_input(self):
        self.assertEqual(self.cmd('sEt "my key" "hello world"'), "OK")
        self.assertEqual(self.cmd('gEt "my key"'), '"hello world"')
        self.assertEqual(self.cmd("cOnFiG sEt MAXMEMORY 30"), "OK")
        self.assertEqual(self.cmd("iNfO MEMORY"), "used_memory:17\nmaxmemory:30\nevicted_keys:0")


class ProjectTests(unittest.TestCase):
    def test_repl_process_and_quit(self):
        root = Path(__file__).resolve().parent
        result = subprocess.run([sys.executable, "-B", str(root / "main.py")], input='SET name "Alice"\nGET name\nquit\n', capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertIn('mini-redis> OK\nmini-redis> "Alice"\nmini-redis> ', result.stdout)
        self.assertEqual(result.stderr, "")

    def test_no_forbidden_collections_or_heapq_in_implementation(self):
        root = Path(__file__).resolve().parent
        modules = ["doubly_linked_list.py", "hash_map.py", "min_heap.py", "redis_store.py", "main.py"]
        for filename in modules:
            tree = ast.parse((root / filename).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                self.assertNotIsInstance(node, (ast.Dict, ast.DictComp, ast.Set, ast.SetComp), filename)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, ("dict", "set", "hash"), filename)
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], ("collections", "heapq"), filename)
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn(node.module, ("collections", "heapq"), filename)


if __name__ == "__main__":
    unittest.main(verbosity=2)
