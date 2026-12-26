# Mini Redis

Redis의 핵심 자료구조를 직접 구현한 CLI 기반 문자열 Key-Value 저장소입니다. Python 3.8 이상에서 외부 패키지 없이 실행됩니다. 보너스 과제, 네트워크, 영속성, 동시성은 구현 범위에 포함하지 않습니다.

## 실행 방법

프로젝트 폴더에서 다음 명령을 실행합니다.

```bash
python main.py
```

`exit` 또는 `quit`으로 종료합니다. WSL에서 `python` 명령이 없으면 `python3 main.py`를 사용합니다. 프로그램 종료 시 메모리에만 있는 데이터는 모두 사라집니다.

### 실행 예시

```text
mini-redis> CONFIG SET maxmemory 30
OK
mini-redis> SET user:1 "Alice"
OK
mini-redis> SET user:2 "Bob"
OK
mini-redis> SET user:3 "Charlie"
OK
mini-redis> GET user:1
(nil)
mini-redis> INFO memory
used_memory:22
maxmemory:30
evicted_keys:1
mini-redis> EXPIRE user:2 3
(integer) 1
mini-redis> TTL user:2
(integer) 2
```

TTL 값은 명령 입력 시점에 따라 달라질 수 있습니다. 만료 시간이 지난 뒤 `GET user:2`는 `(nil)`, `TTL user:2`는 `(integer) -2`를 반환합니다.

## 명령어

| 명령어 | 설명 | 출력 |
|---|---|---|
| SET key value | 저장 및 LRU 갱신, 기존 TTL 초기화 | OK / OOM |
| GET key | 조회 및 성공 시 LRU 갱신 | "value" / (nil) |
| DEL key | 삭제 | (integer) 1 또는 0 |
| EXISTS key | 존재 여부 | (integer) 1 또는 0 |
| DBSIZE | 유효한 키 개수 | (integer) N |
| KEYS | 유효한 키 목록 | 번호가 붙은 배열 / (empty array) |
| CONFIG SET maxmemory bytes | 0 이상의 메모리 제한 설정 (0은 무제한) | OK |
| INFO memory | 사용 바이트, 제한, 누적 LRU 제거 수 | 3개 항목 |
| EXPIRE key seconds | 만료 시간 설정 (0 이하이면 즉시 삭제) | (integer) 1 또는 0 |
| TTL key | 남은 시간, 영구 키 -1, 없는 키 -2 | (integer) N |

명령어는 대소문자를 구분하지 않습니다. 키와 값은 대소문자를 구분하며 큰따옴표를 쓴 공백 포함 문자열을 지원합니다. KEYS의 패턴 매칭은 지원하지 않습니다. 숫자 명령은 부호 있는 64비트 정수 범위의 십진수만 허용하며, maxmemory는 음수를 허용하지 않습니다.

## 파일 구조

```text
mini-redis/
  main.py                 CLI 및 출력 형식
  redis_store.py          저장소, LRU, 메모리 및 TTL 관리
  doubly_linked_list.py   이중 연결 리스트 직접 구현
  hash_map.py             체이닝 해시맵 직접 구현
  min_heap.py             최소 힙 직접 구현
  test_mini_redis.py      단위 및 통합 테스트
  README.md
  .gitignore
```

## 핵심 구현 원리

### 해시맵

직접 설계한 다항식 해시 함수는 문자 코드 값을 이용해 `h = 31*h + ord(c)`를 누적하며, 64비트 범위로 제한합니다. `h % 버킷 수`로 버킷을 선택합니다. 동일한 버킷에 여러 키가 들어오는 충돌은 이중 연결 리스트 체이닝으로 처리하고, 개별 키 비교로 정확한 항목을 찾습니다. 로드 팩터가 0.75를 **초과**하면 버킷을 2배로 확장하고 모든 키의 버킷 인덱스를 재계산합니다. 평균적인 탐색/삽입/삭제는 O(1), 최악의 충돌은 O(n), 확장은 O(n)입니다. 해시 계산 자체는 키 문자열 길이에 비례합니다.

### LRU

리스트의 head는 가장 최근에 사용된 키, tail은 가장 오래 사용되지 않은 키입니다. 해시맵의 저장 항목이 LRU 노드 참조를 담고 있기 때문에 노드를 검색하지 않아도 됩니다. SET과 성공한 GET만 해당 노드를 head로 옮깁니다. 이중 연결 리스트 삽입, 삭제, 이동은 직접 노드 참조를 이용하여 O(1)이며, 해시맵 탐색을 포함한 LRU 갱신은 평균 O(1)입니다.

### 메모리

`used_memory`는 모든 유효한 키/값의 UTF-8 바이트 합계입니다(노드·버킷 등 오버헤드 제외). SET 전에 단일 항목의 크기를 점검하며, 제한보다 크면 기존 데이터와 TTL/LRU를 변경하지 않고 OOM을 반환합니다. 새 키는 크기 전체를 더하고, 덮어쓰기는 새 크기와 기존 크기의 차이만큼 갱신합니다. 제한 초과 시 tail부터 제거하고 `used_memory` 및 `evicted_keys`를 갱신합니다. TTL 만료나 DEL로 제거된 키는 `evicted_keys`에 포함하지 않습니다. CONFIG로 제한을 낮추면 즉시 같은 LRU 정책을 적용하는 방식으로 구현했습니다.

### TTL

최소 힙에는 `(expire_at, key)` 튜플을 삽입하며 가장 빠른 만료 시간은 루트의 O(1) 조회로 확인할 수 있습니다. 시스템 시각 변경 영향을 피하기 위해 `time.monotonic_ns()`를 사용합니다. 각 데이터 명령 실행 전에 이미 만료된 힙 루트만 꺼내므로 모든 키를 매번 순회하지 않습니다. TTL은 남은 시간의 초 단위 내림을 사용합니다.

SET 덮어쓰기, DEL, LRU 제거, EXPIRE 재설정 시 예전 힙 레코드는 lazy deletion으로 무효화합니다. 힙에서 레코드를 꺼낼 때 현재 저장 항목의 만료 시간이 같은지 확인하므로 삭제 후 같은 키가 재생성되어도 오래된 레코드가 새 키를 잘못 삭제하지 않습니다. 데이터와 LRU는 즉시 제거되며, 무효화된 힙 레코드는 만료 시각에 제거됩니다. 장기간의 만료 시간을 반복해서 설정하면 그 시각까지 무효 레코드가 힙에 남는 것이 이 구현의 한계입니다. 별도의 백그라운드 스레드 없이 다음 정상 데이터 명령에서 만료를 처리합니다.

힙의 삽입/삭제는 O(log h), 최솟값 조회는 O(1)입니다(h는 현재 힙 레코드 수). 명령 하나가 여러 만료 항목이나 LRU 항목을 제거하는 경우에는 제거 개수만큼 추가 비용이 듭니다.

## 테스트

```bash
python -m unittest -v
```

이중 연결 리스트의 연결/경계 처리, 해시 충돌 및 여러 번의 버킷 확장, 최소 힙, 10개 명령어, UTF-8 메모리, LRU 제거 순서, OOM, TTL 재설정/만료/삭제/재삽입, CLI 오류 형식 및 실제 REPL에서의 종료를 확인합니다. TTL 단위 테스트는 가짜 시계를 사용해 대기 없이 동일한 시간 조건을 재현합니다. Python AST 검사로 구현 파일에서 금지된 `dict`, `set`, `collections`, 내장 `hash`, `heapq`를 직접 사용하지 않는 것도 확인합니다. Python 리스트는 버킷, 힙의 배열 저장소 및 순차 결과에만 사용합니다.
