"""Measure the full local fixture lifecycle with no cloud traffic."""
from statistics import median
from time import perf_counter

from recovery import drill


if __name__ == "__main__":
    for size in (1024, 1024 * 1024):
        values = []
        for _ in range(100):
            start = perf_counter()
            result = drill("healthy", size)
            if result["decision"] != "promote":
                raise RuntimeError(result)
            values.append((perf_counter() - start) * 1000)
        print(f"{size} padding bytes, n=100, median={median(values):.3f} ms, "
              f"p95={sorted(values)[94]:.3f} ms")
