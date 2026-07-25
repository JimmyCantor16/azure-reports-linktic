window.DATOS = {
  "nombre": "Azure Reports LinkTic",
  "titulo": "Resumen de Azure",
  "descripcion": "Estado y costos de tus proyectos de Azure, de un vistazo. (datos de ejemplo — conecta tu suscripción para los reales)",
  "tema": "vidrio",
  "secciones": [
    "Resumen",
    "Recursos",
    "Costos"
  ],
  "kpis": [
    {
      "etiqueta": "Recursos totales",
      "valor": "42",
      "delta": "+3 este mes",
      "icono": "☁️"
    },
    {
      "etiqueta": "Grupos de recursos",
      "valor": "7",
      "delta": "sin cambios",
      "icono": "📁"
    },
    {
      "etiqueta": "Costo del mes",
      "valor": "$8,450",
      "delta": "+6%",
      "baja": true,
      "icono": "💳"
    },
    {
      "etiqueta": "Tipos de recurso",
      "valor": "13",
      "delta": "+1",
      "icono": "🧩"
    }
  ],
  "grafica_lineas": {
    "titulo": "Costo mensual",
    "datos": [
      {
        "etiqueta": "Ene",
        "valor": 7200
      },
      {
        "etiqueta": "Feb",
        "valor": 7600
      },
      {
        "etiqueta": "Mar",
        "valor": 7400
      },
      {
        "etiqueta": "Abr",
        "valor": 8100
      },
      {
        "etiqueta": "May",
        "valor": 8450
      }
    ]
  },
  "grafica_barras": {
    "titulo": "Recursos por tipo",
    "datos": [
      {
        "etiqueta": "VM",
        "valor": 12
      },
      {
        "etiqueta": "Storage",
        "valor": 9
      },
      {
        "etiqueta": "SQL",
        "valor": 6
      },
      {
        "etiqueta": "Web",
        "valor": 8
      }
    ]
  },
  "tabla": {
    "titulo": "Recursos",
    "columnas": [
      "Nombre",
      "Tipo",
      "Grupo",
      "Estado"
    ],
    "filas": [
      [
        "core-vm-01",
        "Virtual Machine",
        "prod-rg",
        {
          "texto": "Operativo",
          "estado": "ok"
        }
      ],
      [
        "sql-prod",
        "SQL Database",
        "prod-rg",
        {
          "texto": "Advertencia",
          "estado": "alerta"
        }
      ],
      [
        "blobstore1",
        "Storage",
        "data-rg",
        {
          "texto": "Operativo",
          "estado": "ok"
        }
      ],
      [
        "app-web",
        "App Service",
        "web-rg",
        {
          "texto": "Operativo",
          "estado": "ok"
        }
      ]
    ]
  }
};
