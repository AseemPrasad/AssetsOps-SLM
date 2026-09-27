import argparse
import asyncio
import logging
from datetime import datetime, timezone

from apps.simulator.db_ingester import DirectDBIngester
from apps.simulator.engine import DeterministicPlantSimulator, OperatingState
from apps.simulator.mqtt_publisher import MQTTPublisher
from database.connection import AsyncSessionLocal, init_db
from database.seeds.seed import run_seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("assetops.simulator.cli")


def parse_args():
    parser = argparse.ArgumentParser(description="AssetOps-SLM Industrial Telemetry Simulator CLI")
    subparsers = parser.add_subparsers(dest="command", help="Simulator commands")

    # Command: run
    run_parser = subparsers.add_parser("run", help="Start continuous plant simulation")
    run_parser.add_argument("--interval", type=float, default=2.0, help="Step interval in seconds")
    run_parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    run_parser.add_argument("--direct-db", action="store_true", help="Ingest directly to database")

    # Command: inject
    inject_parser = subparsers.add_parser("inject", help="Inject anomaly scenario into simulator")
    inject_parser.add_argument("asset_id", type=str, help="Target asset ID (e.g., COMPRESSOR-01, PUMP-101)")
    inject_parser.add_argument("scenario", type=str, help="Anomaly scenario type")
    inject_parser.add_argument("--metric", type=str, default=None, help="Target metric name")
    inject_parser.add_argument("--duration", type=int, default=50, help="Duration in simulation steps")
    inject_parser.add_argument("--intensity", type=float, default=1.0, help="Scenario intensity multiplier")

    # Command: state
    state_parser = subparsers.add_parser("state", help="Set asset operating state")
    state_parser.add_argument("asset_id", type=str, help="Target asset ID")
    state_parser.add_argument(
        "state", type=str, choices=["NORMAL", "STARTUP", "SHUTDOWN", "HIGH_LOAD", "IDLE", "DEGRADED"]
    )

    return parser.parse_args()


async def main_async():
    args = parse_args()
    simulator = DeterministicPlantSimulator(seed=args.seed if hasattr(args, "seed") else 42)
    mqtt_pub = MQTTPublisher()
    mqtt_pub.connect()

    if args.command == "run":
        logger.info(f"Starting simulated plant (10 assets across 3 zones). Interval: {args.interval}s")
        await init_db()
        await run_seed()

        try:
            while True:
                now = datetime.now(timezone.utc)
                points = simulator.step_entire_plant(timestamp=now)

                # 1. Publish to MQTT
                pub_count = mqtt_pub.publish_points(points)

                # 2. Ingest to DB if enabled
                if args.direct_db:
                    async with AsyncSessionLocal() as session:
                        await DirectDBIngester.ingest_points(session, points)

                logger.info(f"Generated {len(points)} telemetry points across 3 zones. MQTT Published: {pub_count}")
                await asyncio.sleep(args.interval)
        except KeyboardInterrupt:
            logger.info("Simulator stopped by user.")
        finally:
            mqtt_pub.disconnect()

    elif args.command == "inject":
        logger.info(
            f"Injected anomaly scenario '{args.scenario}' into {args.asset_id} (Duration: {args.duration} steps)"
        )
        simulator.inject_scenario(
            scenario_type=args.scenario,
            target_asset=args.asset_id,
            target_metric=args.metric,
            duration_steps=args.duration,
            intensity=args.intensity,
        )

    elif args.command == "state":
        st = OperatingState(args.state)
        simulator.set_operating_state(args.asset_id, st)
        logger.info(f"Set operating state of asset {args.asset_id} to '{args.state}'")

    else:
        logger.info("Use --help to see available simulator commands.")


def main():
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
