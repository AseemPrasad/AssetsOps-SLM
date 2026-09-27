import asyncio
import json

from packages.slm_runtime.benchmark import SLMRuntimeBenchmarker


async def main():
    benchmarker = SLMRuntimeBenchmarker()
    res = await benchmarker.run_benchmark()
    print(json.dumps(res.model_dump(), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
