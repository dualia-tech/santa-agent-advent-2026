# Reglas de negocio del agente (valores de ejemplo, ajustables)

# Estados que maneja el agente. 
STATUS_REPLIED = "Respondió"
STATUS_INTERESTED = "Interesado"
STATUS_NO_REPLY = "Sin respuesta"
CLOSED_STATUSES = {"Ganada", "Perdida"}   # nunca reciben seguimiento

# Días mínimos sin contacto para hacer seguimiento, según el estado.
# "Respondió" no aparece aquí: siempre es prioridad, sin importar los días.
NO_REPLY_DAYS = 5
INTERESTED_DAYS = 3
MIN_DAYS_BY_STATUS = {
    STATUS_NO_REPLY: NO_REPLY_DAYS,
    STATUS_INTERESTED: INTERESTED_DAYS,
}

MAX_FOLLOW_UPS = 3                        # después, se sugiere cerrar
MAX_DRAFTS_PER_RUN = 5