from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from pydantic import BaseModel, field_validator
from datetime import date, datetime
from app.dbmodels import db_lm_gasto, db_lm_ingreso, db_lm_titular, db_lm_tipo_gasto, db_lm_tipo_ingreso
from app.core.database import get_db

router = APIRouter()

# ----- MODELO DE ENTRADA -----
class FiltroBalance(BaseModel):
    fecha_desde: date
    fecha_hasta: date
    cod_titular: Optional[List[int]] = None
    codigo_moneda: str = "ARS"

    @field_validator("fecha_desde", "fecha_hasta", mode="before")
    @classmethod
    def parse_fecha(cls, v):
        if isinstance(v, str):
            v = v.replace("/", "-").strip()
            return date.fromisoformat(v[:10])
        elif isinstance(v, datetime):
            return v.date()
        return v

# ----- MODELO DE DETALLE DE MOVIMIENTO -----
class MovimientoBalance(BaseModel):
    id: Optional[int] = None
    fecha: date
    tipo: str  # "INGRESO" o "GASTO"
    titular: str
    cod_titular: int
    concepto: str
    cod_concepto: int
    detalle: Optional[str] = None
    codigo_moneda: str
    monto: float

# ----- MODELO DE SALIDA DE BALANCE -----
class BalanceSalida(BaseModel):
    fecha_desde: date
    fecha_hasta: date
    codigo_moneda: str
    total_ingresos: float
    total_gastos: float
    balance_neto: float
    estado: str  # "SUPERAVIT", "DEFICIT", "EQUILIBRADO"
    porcentaje_gastos_vs_ingresos: float
    cantidad_ingresos: int
    cantidad_gastos: int
    movimientos: List[MovimientoBalance]

@router.post("/api/consolidado_balance", response_model=BalanceSalida)
async def obtener_balance(filtros: FiltroBalance, db=Depends(get_db)):
    """
    Endpoint que calcula automáticamente el balance general (Ingresos - Gastos)
    y consolida los movimientos de un período determinado.
    """
    try:
        gastos_raw = db_lm_gasto.get_gastos_filtrados(
            session=db,
            fecha_desde=filtros.fecha_desde,
            fecha_hasta=filtros.fecha_hasta,
            cod_titular=filtros.cod_titular,
            codigo_moneda=filtros.codigo_moneda
        )

        ingresos_raw = db_lm_ingreso.get_ingresos_filtrados(
            session=db,
            fecha_desde=filtros.fecha_desde,
            fecha_hasta=filtros.fecha_hasta,
            cod_titular=filtros.cod_titular,
            codigo_moneda=filtros.codigo_moneda
        )

        titulares_cache = {}
        def get_titular_nombre(cod: int) -> str:
            if cod not in titulares_cache:
                titulares_cache[cod] = db_lm_titular.get_descripcion_titular(db, cod)
            return titulares_cache[cod]

        tipos_gasto_cache = {}
        def get_gasto_nombre(cod: int) -> str:
            if cod not in tipos_gasto_cache:
                tipos_gasto_cache[cod] = db_lm_tipo_gasto.get_descripcion_tipo(db, cod)
            return tipos_gasto_cache[cod]

        tipos_ingreso_cache = {}
        def get_ingreso_nombre(cod: int) -> str:
            if cod not in tipos_ingreso_cache:
                tipos_ingreso_cache[cod] = db_lm_tipo_ingreso.get_descripcion_tipo(db, cod)
            return tipos_ingreso_cache[cod]

        movimientos: List[MovimientoBalance] = []

        total_gastos = 0.0
        for g in gastos_raw:
            monto = float(g.monto or 0.0)
            total_gastos += monto
            fecha_item = g.fecha.date() if isinstance(g.fecha, datetime) else g.fecha
            movimientos.append(
                MovimientoBalance(
                    id=getattr(g, 'id', None),
                    fecha=fecha_item,
                    tipo="GASTO",
                    titular=get_titular_nombre(g.cod_titular),
                    cod_titular=g.cod_titular,
                    concepto=get_gasto_nombre(g.cod_gasto),
                    cod_concepto=g.cod_gasto,
                    detalle=getattr(g, 'detalle', None),
                    codigo_moneda=g.codigo_moneda,
                    monto=monto
                )
            )

        total_ingresos = 0.0
        for i in ingresos_raw:
            monto = float(i.monto or 0.0)
            total_ingresos += monto
            fecha_item = i.fecha.date() if isinstance(i.fecha, datetime) else i.fecha
            movimientos.append(
                MovimientoBalance(
                    id=getattr(i, 'id', None),
                    fecha=fecha_item,
                    tipo="INGRESO",
                    titular=get_titular_nombre(i.cod_titular),
                    cod_titular=i.cod_titular,
                    concepto=get_ingreso_nombre(i.cod_ingreso),
                    cod_concepto=i.cod_ingreso,
                    detalle=getattr(i, 'detalle', None),
                    codigo_moneda=i.cod_moneda,
                    monto=monto
                )
            )

        # Ordenar movimientos por fecha descendente
        movimientos.sort(key=lambda x: x.fecha, reverse=True)

        balance_neto = round(total_ingresos - total_gastos, 2)
        total_ingresos = round(total_ingresos, 2)
        total_gastos = round(total_gastos, 2)

        if balance_neto > 0:
            estado = "SUPERAVIT"
        elif balance_neto < 0:
            estado = "DEFICIT"
        else:
            estado = "EQUILIBRADO"

        porcentaje_gastos = round((total_gastos / total_ingresos * 100), 2) if total_ingresos > 0 else 0.0

        return BalanceSalida(
            fecha_desde=filtros.fecha_desde,
            fecha_hasta=filtros.fecha_hasta,
            codigo_moneda=filtros.codigo_moneda,
            total_ingresos=total_ingresos,
            total_gastos=total_gastos,
            balance_neto=balance_neto,
            estado=estado,
            porcentaje_gastos_vs_ingresos=porcentaje_gastos,
            cantidad_ingresos=len(ingresos_raw),
            cantidad_gastos=len(gastos_raw),
            movimientos=movimientos
        )

    except Exception as e:
        print("🔥 ERROR en consolidado_balance:", e)
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
