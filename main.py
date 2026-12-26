"""CLI parser, Redis-style output, and interactive read-eval-print loop."""

import json
import shlex

from redis_store import OutOfMemoryError, RedisStore


INTEGER_ERROR = "(error) ERR value is not an integer or out of range"
OOM_ERROR = "(error) OOM command not allowed when used_memory > 'maxmemory'"


def _integer(number):
    return "(integer) " + str(number)


def _quote(value):
    return json.dumps(value, ensure_ascii=False)


def _argument_error(command):
    return "(error) ERR wrong number of arguments for '" + command + "' command"


def _unknown(command):
    return "(error) ERR unknown command '" + command + "'"


def _parse_integer(text):
    """Accept signed decimal integers in the signed 64-bit Redis-style range."""
    digits = text[1:] if text.startswith(("-", "+")) else text
    if not digits or any(char < "0" or char > "9" for char in digits):
        raise ValueError("invalid integer")
    number = int(text)
    if not -(2 ** 63) <= number <= 2 ** 63 - 1:
        raise ValueError("integer out of range")
    return number


def execute(store, line):
    """Parse one input line and return its Redis-style response (or empty text)."""
    try:
        tokens = shlex.split(line)
    except ValueError:
        return "(error) ERR invalid input syntax"
    if not tokens:
        return ""
    command = tokens[0].upper()
    args = tokens[1:]
    if command == "SET":
        if len(args) != 2:
            return _argument_error(command)
        try:
            store.set(args[0], args[1])
        except OutOfMemoryError:
            return OOM_ERROR
        return "OK"
    if command == "GET":
        if len(args) != 1:
            return _argument_error(command)
        value = store.get(args[0])
        return "(nil)" if value is None else _quote(value)
    if command == "DEL":
        if len(args) != 1:
            return _argument_error(command)
        return _integer(store.delete(args[0]))
    if command == "EXISTS":
        if len(args) != 1:
            return _argument_error(command)
        return _integer(store.exists(args[0]))
    if command == "DBSIZE":
        if args:
            return _argument_error(command)
        return _integer(store.dbsize())
    if command == "KEYS":
        if args:
            return _argument_error(command)
        keys = store.keys()
        if not keys:
            return "(empty array)"
        return "\n".join(str(i) + ". " + _quote(key) for i, key in enumerate(keys, 1))
    if command == "CONFIG":
        if len(args) != 3:
            return _argument_error(command)
        if args[0].upper() != "SET" or args[1].lower() != "maxmemory":
            return "(error) ERR unsupported CONFIG option"
        try:
            store.set_maxmemory(_parse_integer(args[2]))
        except ValueError:
            return INTEGER_ERROR
        return "OK"
    if command == "INFO":
        if len(args) != 1:
            return _argument_error(command)
        if args[0].lower() != "memory":
            return "(error) ERR unsupported INFO section"
        used, limit, evicted = store.info_memory()
        return "used_memory:{}\nmaxmemory:{}\nevicted_keys:{}".format(used, limit, evicted)
    if command == "EXPIRE":
        if len(args) != 2:
            return _argument_error(command)
        try:
            seconds = _parse_integer(args[1])
        except ValueError:
            return INTEGER_ERROR
        return _integer(store.expire(args[0], seconds))
    if command == "TTL":
        if len(args) != 1:
            return _argument_error(command)
        return _integer(store.ttl(args[0]))
    return _unknown(command)


def main():
    """Repeatedly read commands, print results, and exit on quit/exit or EOF."""
    store = RedisStore()
    while True:
        try:
            line = input("mini-redis> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip().lower() in ("exit", "quit"):
            break
        result = execute(store, line)
        if result:
            print(result)


if __name__ == "__main__":
    main()
