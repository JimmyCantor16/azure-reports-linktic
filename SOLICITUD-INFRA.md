# Solicitud a Infraestructura — Azure Reports LinkTic (prueba)

## Contexto (30 segundos)
Estamos probando **Azure Reports LinkTic**, una herramienta **local** que genera
reportes/tableros de Azure para gerentes. Corre en el equipo de la persona y usa
su **propia sesión de `az login`** (no hay servidor central ni secretos guardados
en ningún lado). Necesita:
- **LEER** recursos y costos (solo lectura).
- **PUBLICAR** el reporte como *Azure Workbook* en **un grupo de recursos dedicado**
  (única escritura, acotada; no toca ningún recurso de producción).

Todo es **mínimo privilegio**: solo lectura en la suscripción y escritura únicamente
en un grupo de recursos nuevo para reportes.

## Qué pedimos (roles RBAC)

| Rol | Alcance (scope) | Para qué | Riesgo |
|---|---|---|---|
| **Reader** | Suscripción (o los grupos de recursos de los proyectos a reportar) | Listar recursos (Azure Resource Graph) | Ninguno (solo lectura) |
| **Cost Management Reader** | Misma suscripción | Leer costos (Cost Management) | Ninguno (solo lectura) |
| **Monitoring Contributor** | **Solo** el grupo `rg-reportes-linktic` (nuevo) | Crear/actualizar el *Workbook* del reporte | Acotado a ese grupo; no toca producción |

**Para quién:** las cuentas que harán la prueba —
- `jimmy.cantor@linktic.com` (desarrollo/prueba)
- `<correo-de-la-gerente>@linktic.com` (quien generará el reporte)

> **Bloqueo actual a resolver primero:** hoy `jimmy.cantor@linktic.com` es una
> cuenta **"tenant level" sin ninguna suscripción asignada**. El primer paso es
> darle acceso a **una suscripción** (la de los proyectos a reportar); sin eso,
> `az login` no ve nada.

## Comandos que Infra puede ejecutar (Azure CLI)

```bash
SUB="<id-de-la-suscripcion>"
USUARIO="jimmy.cantor@linktic.com"   # repetir para el correo de la gerente

# 1) Lectura de recursos y costos (solo lectura, sin riesgo)
az role assignment create --assignee "$USUARIO" --role "Reader" \
  --scope "/subscriptions/$SUB"
az role assignment create --assignee "$USUARIO" --role "Cost Management Reader" \
  --scope "/subscriptions/$SUB"

# 2) Grupo dedicado para publicar los reportes (Workbooks)
az group create --name rg-reportes-linktic --location eastus --subscription "$SUB"
az role assignment create --assignee "$USUARIO" --role "Monitoring Contributor" \
  --scope "/subscriptions/$SUB/resourceGroups/rg-reportes-linktic"
```

*(Región `eastus` de ejemplo — usar la que Infra prefiera. Repetir el bloque para
la cuenta de la gerente.)*

## Alternativa (si Infra prefiere NO dar acceso a personas)
Crear **un service principal** con esos mismos 3 roles y pasarnos sus credenciales
(tenant/client/secret/subscription). La app puede usarlas en vez del `az login`
del usuario. (Menos cómodo para la prueba, pero válido para automatizar después.)

## Qué NO pedimos (para tranquilidad de Infra)
- **Nada de escritura** sobre recursos existentes ni sobre la suscripción completa.
- **No** roles de Owner ni Contributor amplios.
- La única escritura es **crear/editar Workbooks dentro de `rg-reportes-linktic`**.
