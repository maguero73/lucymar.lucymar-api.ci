from sqlalchemy import Column, Integer, Numeric, DateTime, Date, String, Float, extract, func
from app.core.database import DBBase
from datetime import datetime, timedelta, timezone, date
from sqlalchemy.orm import Session

ARG_TZ = timezone(timedelta(hours=-3))  # UTC-3 Argentina



class DBLMIngreso(DBBase):
    __tablename__ = "lm_ingresos"

    id = Column(Integer, primary_key=True, index=True)
    cod_ingreso = Column(Integer)
    cod_titular = Column(Integer)   
    monto = Column(Float)
    fecha = Column(Date)
    cod_moneda = Column(String(3))
    tipo_cambio = Column(Float)
    detalle = Column(String(255), nullable=True)
    fecha_creacion = Column(
        Date,
        nullable=False,
        default=lambda: datetime.now(ARG_TZ).date()
    )

#--------------------------------------------------------------------
def get_ingresos(session: Session, offset:int=0, limit:int=1000):
    query=session.query(DBLMIngreso).offset(offset).limit(limit).all()
    return query

#--------------------------------------------------------------------
def get_ingresos_por_moneda(session: Session, codigo_moneda: str):
    """
    Caso de Uso: Reporte por Divisa
    Devuelve todos los ingresos en una moneda específica (ej. 'USD').
    """
    return session.query(DBLMIngreso).filter(DBLMIngreso.cod_moneda == codigo_moneda).all()

#--------------------------------------------------------------------
def get_ingresos_del_mes(session: Session, anio: int, mes: int):
    """
    Caso de Uso: Cierre Mensual
    Devuelve los ingresos dentro de un rango de fechas (mes completo).
    """
    # Crear fecha inicio (día 1 del mes)
    fecha_inicio = datetime(anio, mes, 1)
    
    # Calcular fecha fin (día 1 del mes siguiente)
    if mes == 12:
        fecha_fin = datetime(anio + 1, 1, 1)
    else:
        fecha_fin = datetime(anio, mes + 1, 1)
        
    # Filtramos: fecha >= inicio Y fecha < fin
    return session.query(DBLMIngreso).filter(
        DBLMIngreso.fecha >= fecha_inicio,
        DBLMIngreso.fecha < fecha_fin
    ).all()

#------------------------------------------------------------------------

def get_ingresos_filtrados(
    session: Session, fecha_desde: date = None, fecha_hasta: date = None,
    cod_titular: list[int] = None, cod_ingreso: list[int] = None, 
    codigo_moneda: str = None
):
    """
    Construye una query dinámica aplicando filtros solo si se proporcionan.
    """
    query = session.query(DBLMIngreso)

    if fecha_desde:
        if isinstance(fecha_desde, datetime):
            fecha_desde = fecha_desde.date()
        elif isinstance(fecha_desde, str):
            fecha_desde = date.fromisoformat(fecha_desde[:10])
        query = query.filter(DBLMIngreso.fecha >= fecha_desde)
    
    if fecha_hasta:
        if isinstance(fecha_hasta, datetime):
            fecha_hasta = fecha_hasta.date()
        elif isinstance(fecha_hasta, str):
            fecha_hasta = date.fromisoformat(fecha_hasta[:10])
        query = query.filter(DBLMIngreso.fecha <= fecha_hasta)

    if cod_titular:
        titulares_validos = [c for c in cod_titular if c > 0]
        if titulares_validos:
            query = query.filter(DBLMIngreso.cod_titular.in_(titulares_validos))
    
    if cod_ingreso:
        ingresos_validos = [c for c in cod_ingreso if c > 0]
        if ingresos_validos:
            query = query.filter(DBLMIngreso.cod_ingreso.in_(ingresos_validos))

    if codigo_moneda:
        query = query.filter(DBLMIngreso.cod_moneda == codigo_moneda)

    return query.all()

#-----------------------------------------------------------------------------
def get_ingresos_anuales(
    session: Session,
    cod_titular: int = 0,
    cod_ingreso: int = 0
):
    query = session.query(
        extract('year', DBLMIngreso.fecha).label('anio'),
        func.sum(DBLMIngreso.monto).label('total')
    )

    if cod_titular != 0:
        query = query.filter(
            DBLMIngreso.cod_titular == cod_titular
        )

    if cod_ingreso != 0:
        query = query.filter(
            DBLMIngreso.cod_ingreso == cod_ingreso
        )

    return (
        query
        .group_by(extract('year', DBLMIngreso.fecha))
        .order_by(extract('year', DBLMIngreso.fecha))
        .all()
    )