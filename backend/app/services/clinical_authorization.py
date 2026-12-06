"""Clinical permissions that cannot be delegated to a non-clinical role."""
from fastapi import HTTPException


def require_doctor_validation(user):
    roles = user.roles
    if not any(role.name == 'DOCTOR' for role in roles):
        raise HTTPException(status_code=403, detail='Only doctors may validate or reject disease cases.')
    if not any(p.code == 'DISEASE_CASE_VALIDATE' for role in roles for p in role.permissions):
        raise HTTPException(status_code=403, detail='Disease-case validation permission is required.')
    return user
