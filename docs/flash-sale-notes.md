# Flash sales: the queue for one stock row

500 buyers try to buy 50 pieces at the same moment. The shop never oversells. The price is that
buyers wait. All numbers are from one Windows development computer with a stand-in Redis, 4 API
processes, the test program and the database on the same machine
([db-performance.md](db-performance.md)). They say nothing about the launch server.

## Measured

Every run: exactly **50 sales**, 450 "out of stock", **0 oversold**, unless noted.

### Pool sizes (2026-11-30, demo data, three runs each)

| Pool + overflow per process (connections in all) | p95 of "place order" | Median | Mean wait for a connection | p95 wait for the row lock |
| --- | --- | ---: | --- | --- |
| 4 + 2 (24) | 4.4, 4.1, 5.2 s | **4.4 s** | 2.1 to 2.7 s | 0.2 to 0.5 s |
| 8 + 4 (48) | 6.1, 4.7, 5.0 s | 5.0 s | 2.1 to 3.1 s | 2.3 to 3.8 s |
| 15 + 5 (80) | 5.6, 6.0, 5.3 s | 5.6 s | 2.3 to 2.7 s | 4.0 to 4.7 s |

### Medium data (300,000 orders, 2026-11-29, pool 4 + 2)

| | Before the "sold out" check (2 runs) | After (4 runs) |
| --- | --- | --- |
| p95 seen by the buyer | 6.3 and 6.7 s | 4.7 to 6.3 s |
| p95 inside the API | 5.4 and 5.9 s | 3.9 to 5.0 s |

The two tables used different data and cannot be compared with each other.

## Why a bigger pool does not help

1. To sell a piece, an order locks that product's stock row until its whole transaction ends
   (about 45 statements). Everybody else who wants the same product **stands in line for that one
   row**. This is what stops overselling.
2. So only one sale of this product happens at a time, however many connections exist.
3. A bigger pool lets more requests leave the pool queue and join the row queue. The wait moves,
   it does not shrink.
4. It also costs: each connection takes database memory and processor time, and processes x pool
   must stay under `max_connections`. With 80 connections the longest a request waited for its
   locks was 4.6 to 5.2 s (all its lock statements together), close to the 5 s timeout of one
   statement, after which a buyer is told "busy".

The ranges of the three sizes overlap and there are only three runs each: read it as "no gain".
**Keep 4 + 2.**

Already done: "place order" first reads the free stock without a lock and refuses a sold out order
there. Only buyers who arrive while pieces are left still queue.

## One safe idea for later (not built)

**A sale counter in Redis for each product on flash sale, which admits only as many buyers as
there are pieces. Everybody admitted then goes through the normal database check.**

1. When the sale starts, the counter is set to the number of free pieces.
2. "Place order" takes the wanted quantity from the counter in one atomic step. Nothing left: answer
   "sold out" at once, without asking for a database connection.
3. Admitted: the order runs exactly as today, with the row lock and the stock rules.
4. The order fails, is cancelled or its payment hold expires: the pieces go back to the counter.

What keeps it safe:

- **The database stays the only judge of stock.** A wrong counter can never cause an oversale: if
  it admits too many, the database refuses them as today.
- The risk is the other direction: pieces handed out and never returned (a process dies) would
  stay unsold. A job must therefore set the counter again from the database every few seconds, and
  the counter must expire.
- Redis down or the counter missing: skip it and behave as today.

Tests it would need: never oversold with a counter that is too high; every piece sold in the end
when orders fail after admission; correct behaviour with Redis down.

Build it only if the launch server's flash sale test shows waiting that customers would notice.
Measure first: [../backend/scripts/loadtest/README.md](../backend/scripts/loadtest/README.md).
