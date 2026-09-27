import argparse
import asyncio
import json
import os
import sys

from database.connection import db_url, engine
from models.db import Base
from packages.audit.audit_logger import AuditLogger
from packages.config import settings


def backup_cmd(args):
    target_dir = args.out or f"./backups/backup_{int(os.path.exists('./') and sys.maxsize)}"
    os.makedirs(target_dir, exist_ok=True)
    print(f"Creating Disaster Recovery Backup in '{target_dir}'...")

    # 1. Backup Database
    db_file = db_url.replace("sqlite+aiosqlite:///", "")
    if os.path.exists(db_file):
        import shutil
        shutil.copyfile(db_file, os.path.join(target_dir, "assetops_slm.db"))
        print(" -> DB Backup: COMPLETE")

    # 2. Backup Config & Secrets
    env_file = ".env"
    if os.path.exists(env_file):
        import shutil
        shutil.copyfile(env_file, os.path.join(target_dir, ".env.backup"))
        print(" -> Config/Secrets Backup: COMPLETE")

    # 3. Export Audit Data
    async def export_audit():
        from database.connection import AsyncSessionLocal
        logger = AuditLogger()
        async with AsyncSessionLocal() as session:
            jsonl = await logger.export_to_jsonl(session)
            with open(os.path.join(target_dir, "audit_records.jsonl"), "w", encoding="utf-8") as f:
                f.write(jsonl)

    asyncio.run(export_audit())
    print(" -> Audit Data JSONL Export: COMPLETE")
    print(f"Backup procedure finished successfully at '{target_dir}'.")


def restore_cmd(args):
    target_dir = args.src
    print(f"Restoring Disaster Recovery Backup from '{target_dir}'...")
    if not os.path.exists(target_dir):
        print(f"Error: Source backup directory '{target_dir}' does not exist.")
        sys.exit(1)

    # 1. Restore Database
    db_backup = os.path.join(target_dir, "assetops_slm.db")
    if os.path.exists(db_backup):
        import shutil
        db_file = db_url.replace("sqlite+aiosqlite:///", "")
        shutil.copyfile(db_backup, db_file)
        print(" -> DB Restore: COMPLETE")

    # 2. Restore Config
    env_backup = os.path.join(target_dir, ".env.backup")
    if os.path.exists(env_backup):
        import shutil
        shutil.copyfile(env_backup, ".env")
        print(" -> Config Restore: COMPLETE")

    print("Disaster recovery restore completed successfully.")


def main():
    parser = argparse.ArgumentParser(prog="assetops-dr", description="AssetOps-SLM Disaster Recovery & Backup CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    b_parser = subparsers.add_parser("backup", help="Create DB, audit, and config backup")
    b_parser.add_argument("--out", default="./backups/latest", help="Output backup directory")
    b_parser.set_defaults(func=backup_cmd)

    r_parser = subparsers.add_parser("restore", help="Restore DB and config from backup")
    r_parser.add_argument("--src", required=True, help="Source backup directory")
    r_parser.set_defaults(func=restore_cmd)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
