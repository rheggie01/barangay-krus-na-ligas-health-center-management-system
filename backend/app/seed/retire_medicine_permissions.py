"""Remove only the five retired permission codes; preview by default."""
import argparse
from sqlalchemy import select, delete, update
from app.db.session import SessionLocal
from app.models.permission import Permission
from app.models.role import Role
from app.models.association import role_permissions

CODES = ('INVENTORY_VIEW', 'INVENTORY_ADJUST', 'MEDICINE_DISPENSE', 'SENSITIVE_MEDICINE_VIEW', 'SENSITIVE_MEDICINE_DISPENSE')

def run(apply=False):
    with SessionLocal() as db:
        try:
            rows = db.execute(select(Permission.id, Permission.code).where(Permission.code.in_(CODES))).all()
            ids = [row.id for row in rows]
            links = db.execute(select(Role.name, Permission.code).join(role_permissions, Role.id == role_permissions.c.role_id).join(Permission, Permission.id == role_permissions.c.permission_id).where(Permission.code.in_(CODES))).all()
            print("Retired permission records:", len(rows))
            for row in rows:
                print(" -", row.code)
            print("Role assignments:", len(links))
            for role, code in links:
                print(" -", role, code)
            if not apply:
                print("Preview only. No database changes.")
                return
            if ids:
                db.execute(delete(role_permissions).where(role_permissions.c.permission_id.in_(ids)))
                db.execute(delete(Permission).where(Permission.id.in_(ids)))
            db.execute(update(Permission).where(Permission.code == "FORECAST_VIEW").values(description="View disease forecasts"))
            db.commit()
            print("Retired permissions removed. Clinical records and tables unchanged.")
        except Exception:
            db.rollback()
            raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Commit the permission cleanup after backup")
    run(parser.parse_args().apply)
