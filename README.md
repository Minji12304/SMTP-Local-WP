==================================================
 CORREOS DE LOS FORMULARIOS — INSTRUCCIONES
 (3 pasos, 5 minutos)
==================================================

PASO 1
  Guarda los 3 archivos de este paquete en una carpeta
  nueva del escritorio (ejemplo: "correos").

PASO 2 — Ejecutar
  * Windows: doble clic en  EJECUTAR_windows.bat
  * En caso de que tuvieras una Mac: abre "Terminal", escribe  	python3  (y un espacio), arrastra el archivo 	arreglar_correos.py a la ventana y pulsa Enter.

  Si pregunta un correo para la prueba: escribe tu Gmail
  o el que uses, o solo pulsa Enter. Ambas opciones valen.

PASO 3 — Cómo saber que funcionó
  Espera a que salga el bloque "RESUMEN" (puede tardar de 5 a
  15 minutos; si a veces dice "reintentando..." es normal, está
  trabajando, NO la cierres).
  - Cada web debe decir:  OK
  - Debe llegar un correo con asunto "[prueba] ..." a la
    bandeja del correo que pusiste (revisa SPAM la 1a vez).
  - Haz una captura de TODA la pantalla y envíala.

Si algo sale raro
  No borres nada, no toques nada. El script se puede repetir sin problema.

--------------------------------------------------
PRUEBA FINAL DEL FORMULARIO (2 min, opcional)
--------------------------------------------------
 1. Abre la web y llena cualquier formulario como VISITANTE
    (sin entrar a WordPress) usando un correo externo que NO
    tenga cuenta en el WordPress (ej. un Gmail).
 2. Envíalo.
 3. Si la notificación llega a la bandeja del destinatario,
    quedó verificado de punta a punta.
==================================================

CÓMO EDITAR
--------------------------------------------------

Si quieres usarlo en cualquier otro dominio que tenga WP y Forminator, sólo debes editar unos detalles mínimos en el script de python.

Cambia 6 cosas:

1. **HOST** (línea 32): 'ftp.example.com' → FTP del otro hosting.
2. **USER y PW** (líneas 33-34): credenciales FTP del otro hosting.
3. **TEST_DEFAULT** (línea 39): 'info@example.com' → un correo real del otro dominio.
4. **FALLBACK_SITES** (líneas 47-53): la lista de carpetas → carpetas del otro hosting (o deja solo ['public_html']).
5. **Filtro en descubrir()** (líneas 315-316 y 322): donde dice d == 'example.com' or d.endswith('.example.com') → el otro dominio; y dominio = 'example.com' if d == 'public_html' else d → el otro dominio.
6. **Dentro de MU_CONTENT** (líneas 82-84): $from_email = 'info@example.com'; → correo real del otro dominio (y el 'example.com' de la línea siguiente, solo estético).

El SMTP (127.0.0.1:25) y el resto del código no se tocan.