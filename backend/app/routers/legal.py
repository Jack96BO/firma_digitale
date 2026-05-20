from fastapi import APIRouter

from app.core.schemas import LegalProfileResponse

router = APIRouter(prefix="/legal", tags=["legal"])


@router.get("/profile", response_model=LegalProfileResponse)
def legal_profile() -> LegalProfileResponse:
    return LegalProfileResponse(
        fea_supported=True,
        qes_requires_qtsp=True,
        references=[
            "Regolamento (UE) 910/2014 art. 25",
            "Regolamento (UE) 910/2014 art. 26",
            "Regolamento (UE) 910/2014 art. 24",
            "Regolamento (UE) 910/2014 art. 27",
            "Regolamento (UE) 910/2014 art. 42",
            "Circolare AgID n. 2/2017",
            "Circolare AgID n. 3/2017",
        ],
    )
