# EcoBuy - Performance Test Results

Test window: 2026-12-05 09:31 - 09:53 UTC, 16866 requests, 2 errors (0.01%).

## Per-phase results

| phase           |   users |   requests |   rps |   p50_ms |   p95_ms |   errors |   avg_cpu |   max_instances |
|:----------------|--------:|-----------:|------:|---------:|---------:|---------:|----------:|----------------:|
| baseline        |       2 |        932 |  5.18 |      192 |      246 |        0 |      26.1 |               1 |
| pre-sale ramp   |       8 |       2567 | 14.23 |      362 |      557 |        0 |      71.9 |               1 |
| flash-sale peak |      24 |      11830 | 17.89 |     1259 |     2075 |        2 |      71.2 |               2 |
| cool-down       |       2 |       1533 |  5.11 |      205 |      245 |        0 |      26.5 |               2 |

## Scaling events (Azure activity log)

- 09:39:22 UTC - Autoscale scale up initiated -
- 09:39:22 UTC - Autoscale scale up completed -
- 09:59:21 UTC - Autoscale scale down initiated -
- 09:59:21 UTC - Autoscale scale down completed -

## Before vs after scale-out (flash-sale peak)

| metric | before scale-out (1 instance) | after scale-out (2 instances) |
|---|---|---|
| avg CPU % | 94.2 | 63.7 |
| p50 latency ms | 1521 | 1069 |
| p95 latency ms | 2185 | 1927 |
| throughput req/s | 14.83 | 20.39 |

![CPU vs instances](cpu_vs_instances.png)

![Latency](latency_over_time.png)

![Distribution](requests_by_instance.png)