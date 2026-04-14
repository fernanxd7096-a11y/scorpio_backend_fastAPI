from pydantic import BaseModel # La libería pydantic es un estándar que asegura que los datos que entren al sistema sean perfectos. Acá se importa la herramienta BaseModel para crear modelos de datos
from datetime import date # Se importa el formato de fecha oficialde python

class NormalizedSale(BaseModel): # clase con modelo pydantic, y se define las reglas del contrato
    quantity: int # cantidad en formato entero
    price: float # precio en formato decimal
    date: date # fecha en formato fecha oficial de python