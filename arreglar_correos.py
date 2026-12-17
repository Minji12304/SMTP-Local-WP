#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ARREGLAR CORREOS DE LOS FORMULARIOS (Forminator)
============================================================
Un solo comando. No hay que configurar nada.

Qué hace (todo solo):
  1. Se conecta al hosting por FTP seguro.
  2. Busca TODAS las webs WordPress del hosting.
  3. Instala en cada web el corrector de correo (SMTP local del servidor,
     remitente real del dominio) para que las notificaciones de Forminator
     sí lleguen a las bandejas y no se queden solo en WordPress.
  4. Envía un correo de prueba desde cada web y te dice el resultado.
  5. Borra los archivos temporales que usó.

Puede tardar entre 5 y 15 minutos. Es normal que a veces diga
"reintentando": el servidor a veces no atiende y el script solo lo
intenta de nuevo hasta que sale. No lo cierres antes del RESUMEN.
"""
import io
import json
import ftplib
import ssl
import sys
import time
import urllib.request

# ------------------------------------------------------------------ datos
HOST = 'ftp.example.com'
USER = 'z@example.com'
PW   = ' '

MU_NAME       = 'zg-smtp-local.php'
PROBE_NAME    = 'zg_probe.php'
PROBE_KEY     = 'zgsmtp1'
TEST_DEFAULT  = 'info@example.com'

# reintentos por operación (pausas en segundos): el servidor a veces
# no atiende un momento y hay que insistir
PAUSAS = [2, 3, 5, 8, 10, 15, 20, 25, 30, 30, 40, 40]

# lista de respaldo: carpetas de webs conocidas del hosting, por si el
# listado del servidor no responde (la detección real de WordPress se
# hace después archivo por archivo)
FALLBACK_SITES = [
    'public_html', 'acj.example.com', 'aprisco.example.com', 'asesoriasacademicas.example.com',
    'aula.conlace.example.com', 'azul.example.com', 'bioblas.example.com', 'bonanza.example.com',
    'cci.example.com', 'cima.example.com', 'conlace.example.com', 'conlaceaula.example.com',
    'crazydog.example.com', 'cronosflujos.example.com', 'ejesur.example.com', 'example.com',
    'goitiaperfumes.example.com', 'lauravega.example.com', 'lili.example.com',
    'metalfer.example.com', 'minjilab.example.com', 'ovk.example.com', 'real.example.com',
    'shaddai.example.com', 'staging.example.com', 'veneglobal.example.com', 'vr.example.com',
]

# ------------------------------------------------------------------ corrector de correo (mu-plugin, ya probado en producción)
MU_CONTENT = r"""<?php
/**
 * Plugin Name: SMTP LocalEnvía todo el correo de WordPress (Forminator incluido) vía SMTP local del servidor (Exim 127.0.0.1:25, sin auth) con remitente real del dominio para que los correos lleguen a las bandejas (SPF y DKIM alineados). Registra fallos en wp-content/zg_mail_fail.log.
 * Description: 
 * Version: 1.0.0
 */

if (!defined('ABSPATH')) { exit; }

add_action('phpmailer_init', 'zg_smtp_local_config', 999999);

function zg_smtp_local_config($phpmailer) {
    if (!($phpmailer instanceof \PHPMailer\PHPMailer\PHPMailer)) { return; }
    $phpmailer->isSMTP();
    $phpmailer->Host       = '127.0.0.1:25';
    $phpmailer->Port       =  25;
    $phpmailer->SMTPAuth   = false;
    $phpmailer->SMTPSecure = false;
    $phpmailer->SMTPAutoTLS = false;
    $phpmailer->Timeout    = 15;

    // Remitente real: buzon existente en el servidor -> SPF pass + DKIM firmado
    $from_email = 'info@example.com';
    $from_name  = wp_specialchars_decode(get_bloginfo('name'), ENT_QUOTES);
    if ($from_name === '' || $from_name === null) { $from_name = 'example.com'; }

    try {
        $phpmailer->setFrom($from_email, $from_name, 1);
    } catch (\Exception $e) {
        // nombre invalido etc: usar sin nombre
        try { $phpmailer->setFrom($from_email); } catch (\Exception $e2) {}
    }
    // Envelope sender: los rebotes van al buzon info@example.com
    $phpmailer->Sender = $from_email;
}

// Registro de fallos para diagnostico posterior
add_action('wp_mail_failed', 'zg_smtp_local_log_fail', 10, 1);

function zg_smtp_local_log_fail($wp_error) {
    if (!is_wp_error($wp_error)) { return; }
    $log = ABSPATH . 'wp-content/zg_mail_fail.log';
    $linea = '[' . date('Y-m-d H:i:s') . '] ' . $wp_error->get_error_message();
    // detalle completo del error data si existe
    $data = $wp_error->get_error_data();
    if (is_array($data) && isset($data['phpmailer_exception_message'])) {
        $linea .= ' | ' . $data['phpmailer_exception_message'];
    }
    $linea .= "\n";
    @file_put_contents($log, $linea, FILE_APPEND | LOCK_EX);
}
"""

# ------------------------------------------------------------------ archivo temporal de prueba (se sube y se borra solo)
PROBE_TEMPLATE = r"""<?php
// prueba automatica (se borra solo al terminar)
if (!isset($_GET['zgkey']) || $_GET['zgkey'] !== '__KEY__') { http_response_code(403); exit('no'); }
header('Content-Type: application/json; charset=utf-8');
$out = array('php' => PHP_VERSION);
$probe = __DIR__ . '/wp-load.php';
if (!file_exists($probe)) { $out['error'] = 'wp-load no encontrado'; echo json_encode($out); exit; }
require $probe;
$out['site'] = home_url();
$out['corrector_cargado'] = (bool) has_action('phpmailer_init', 'zg_smtp_local_config');
$dest = sanitize_email(isset($_GET['send']) ? $_GET['send'] : '');
if ($dest) {
    $out['wp_mail_dest'] = $dest;
    $asunto = '[prueba] correo de formularios ' . date('H:i:s');
    $cuerpo = "Prueba automatica desde " . home_url() . " (" . date('r') . ")\nSi este correo llego a la bandeja, los formularios (Forminator) ya entregan bien.\n";
    $ok = wp_mail($dest, $asunto, $cuerpo);
    $out['wp_mail_result'] = $ok;
    if (!$ok) {
        $log = WP_CONTENT_DIR . '/zg_mail_fail.log';
        $out['fallo'] = is_file($log) ? mb_substr((string) @file_get_contents($log), -600) : 'wp_mail=false (sin detalle en log)';
    }
}
echo json_encode($out, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
"""

# ------------------------------------------------------------------ FTP con recaudos
class FTP_TLS_OK(ftplib.FTP_TLS):
    """FTP con modo pasivo extendido (EPSV) y reanudacion de sesion TLS
    en el canal de datos, como exigen los servidores modernos."""

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if getattr(self, '_prot_p', False):
            try:
                conn = self.context.wrap_socket(conn, server_hostname=self.host,
                                                session=self.sock.session)
            except Exception:
                conn = self.context.wrap_socket(conn, server_hostname=self.host)
        return conn, size


def linea(txt):
    print(txt, flush=True)


class ClienteFTP:
    """Conexion FTP que se reconecta y reintenta sola cuando el
    servidor se pone quisquilloso."""

    def __init__(self):
        self.ftp = None
        self._conectar()

    def _conectar(self):
        if self.ftp:
            try:
                self.ftp.quit()
            except Exception:
                try:
                    self.ftp.close()
                except Exception:
                    pass
        ctx = ssl._create_unverified_context()
        ftp = FTP_TLS_OK(context=ctx)
        ftp.connect(HOST, 21, timeout=60)
        ftp.login(USER, PW)
        ftp.prot_p()
        try:
            ftp.sendcmd('EPSV')

            def makepasv():
                r = ftp.sendcmd('EPSV')
                puerto = int(r.split('(|||')[1].split('|)')[0])
                return ftp.sock.getpeername()[0], puerto

            ftp.makepasv = makepasv
        except Exception:
            pass
        self.ftp = ftp

    def _reintentando(self, descripcion, operacion):
        ultimo = None
        intentos = [0] + PAUSAS
        for i, pausa in enumerate(intentos):
            if pausa:
                linea('      (reintentando %s, intento %d...)' % (descripcion, i + 1))
                time.sleep(pausa)
                if i % 3 == 0:
                    try:
                        self._conectar()
                    except Exception as e:
                        ultimo = e
                        continue
            try:
                return operacion()
            except ftplib.error_perm:
                raise          # rechazo definitivo (5xx): no es de espera
            except Exception as e:
                ultimo = e
        raise RuntimeError('%s agotó los reintentos: %s' % (descripcion, str(ultimo)[:120]))

    def listar(self, ruta):
        return self._reintentando('listado de ' + ruta,
                                  lambda: self._listar_directo(ruta))

    def _listar_directo(self, ruta):
        salida = []
        self.ftp.retrlines('LIST -a ' + ruta, salida.append)
        if ruta == '.' and not salida:
            # un listado de la raíz vacío es señal de transferencia fallida:
            # provocar reintento
            raise RuntimeError('listado de la raíz llegó vacío')
        return salida

    def existe_archivo(self, ruta):
        # SIZE no usa canal de datos, no necesita reintentos.
        # Importante: hay que pasar a modo binario antes de SIZE,
        # si no el servidor responde "SIZE not allowed in ASCII mode".
        try:
            self.ftp.voidcmd('TYPE I')
            return self.ftp.size(ruta) is not None
        except ftplib.error_perm:
            return False
        except Exception:
            try:
                self._listar_directo(ruta.rsplit('/', 1)[0] or '.')
                return False
            except Exception:
                return False

    def crear_carpeta(self, ruta):
        # MKD no usa canal de datos
        try:
            self.ftp.mkd(ruta)
            return True
        except ftplib.error_perm as e:
            s = str(e).lower()
            return ('already' in s or 'exists' in s or '521' in s)
        except Exception as e:
            s = str(e).lower()
            return ('already' in s or 'exists' in s or '521' in s)

    def subir(self, contenido, ruta):
        datos = io.BytesIO(contenido)
        self._reintentando('subida de ' + ruta,
                           lambda: self.ftp.storbinary('STOR ' + ruta, datos))
        return self.existe_archivo(ruta)

    def borrar(self, ruta):
        def hacer():
            try:
                self.ftp.delete(ruta)
                return True
            except ftplib.error_perm as e:
                if '550' in str(e):     # ya no existe: perfecto
                    return True
                raise
        return self._reintentando('borrado de ' + ruta, hacer)

    def cerrar(self):
        try:
            self.ftp.quit()
        except Exception:
            pass


def parse_ls(lineas):
    dirs = []
    for ln in lineas or []:
        parts = ln.split(None, 8)
        if len(parts) < 9:
            continue
        nombre = parts[8].split(' -> ')[0]
        if parts[0].startswith('d') and not nombre.startswith('.'):
            dirs.append(nombre)
    return dirs


def pedir_destino(auto):
    destino = TEST_DEFAULT
    if auto:
        return destino
    try:
        resp = input('\nCorreo para recibir la prueba (solo Enter = %s): ' % TEST_DEFAULT).strip()
        if resp and '@' in resp and '.' in resp.split('@')[-1]:
            destino = resp
    except (EOFError, KeyboardInterrupt):
        linea('')
    return destino


# ------------------------------------------------------------------ fases
def descubrir(cliente):
    linea('Buscando las webs WordPress del hosting...')
    try:
        dirs = parse_ls(cliente.listar('.'))
    except Exception:
        dirs = []
    if not dirs:
        linea('   (el servidor no dio el listado; uso la lista de carpetas conocidas)')
        dirs = list(FALLBACK_SITES)
    candidatos = [d for d in dirs
                  if d == 'public_html' or d == 'example.com' or d.endswith('.example.com')]
    webs = []
    for d in candidatos:
        # detectar WordPress con SIZE (sin canal de datos, va seguro)
        if (cliente.existe_archivo(d + '/wp-content/plugins/index.php')
                or cliente.existe_archivo(d + '/wp-includes/version.php')):
            dominio = 'example.com' if d == 'public_html' else d
            webs.append((d, dominio))
            linea('   web WordPress: %s  (dominio %s)' % (d, dominio))
    return webs


def instalar_corrector(cliente, sitio):
    ok_dir = cliente.crear_carpeta(sitio + '/wp-content/mu-plugins')
    if not ok_dir:
        return False
    return cliente.subir(MU_CONTENT.encode('utf-8'),
                         sitio + '/wp-content/mu-plugins/' + MU_NAME)


def probar_envio(cliente, sitio, dominio, destino):
    probe = PROBE_TEMPLATE.replace('__KEY__', PROBE_KEY)
    if not cliente.subir(probe.encode('utf-8'), sitio + '/' + PROBE_NAME):
        return 'AVISO', 'no pude subir el archivo de prueba'
    url = 'https://%s/%s?zgkey=%s&send=%s' % (dominio, PROBE_NAME, PROBE_KEY, destino)
    ctx = ssl._create_unverified_context()
    datos, ultimo_err = None, ''
    for _ in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90, context=ctx) as r:
                datos = json.loads(r.read().decode('utf-8', 'replace'))
            break
        except Exception as e:
            ultimo_err = str(e)
            time.sleep(4)
    try:
        cliente.borrar(sitio + '/' + PROBE_NAME)
    except Exception:
        pass
    if datos is None:
        return 'AVISO', 'no pude leer la respuesta de la web (' + ultimo_err[:80] + ')'
    if datos.get('error'):
        return 'AVISO', str(datos['error'])[:120]
    if datos.get('corrector_cargado') is not True:
        return 'AVISO', 'el corrector no se está cargando en WordPress'
    if datos.get('wp_mail_result') is True:
        return 'OK', 'correo de prueba enviado a ' + str(datos.get('wp_mail_dest', destino))
    detalle = str(datos.get('fallo', ''))[:200] or 'sin detalle'
    return 'FALLO', 'WordPress no pudo enviar: ' + detalle


# ------------------------------------------------------------------ principal
def main():
    auto = '--auto' in sys.argv
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    linea('=' * 62)
    linea('  ARREGLAR CORREOS DE LOS FORMULARIOS  -  example.com')
    linea('=' * 62)
    linea('Esto se hace solo. No cierres la ventana hasta el RESUMEN.')
    linea('(Puede tardar de 5 a 15 minutos. Es normal ver "reintentando".)')

    destino = pedir_destino(auto)

    try:
        cliente = ClienteFTP()
    except Exception as e:
        linea('\n[ERROR] No pude conectar con el hosting: %s' % str(e)[:150])
        linea('Revisa tu internet e intenta de nuevo (puedes repetir el')
        linea('script las veces que haga falta). Si sigue igual, haz una')
        linea('captura de pantalla de este mensaje y envíala.')
        return

    try:
        linea('\nConectado al hosting.\n')
        webs = descubrir(cliente)
        if not webs:
            linea('\n[AVISO] No encontré webs WordPress. Haz captura de pantalla y envíala.')
            return

        linea('\nInstalando el corrector de correo en cada web...\n')
        resultados, vistos, repesca = [], set(), []
        for sitio, dominio in webs:
            try:
                ok = instalar_corrector(cliente, sitio)
            except Exception as e:
                linea('   %s ... sin respuesta del servidor, se reintenta al final' % sitio)
                repesca.append((sitio, dominio))
                continue
            if not ok:
                linea('   %s ... ERROR al instalar' % sitio)
                resultados.append((dominio, 'ERROR', 'no se pudo instalar el corrector'))
                continue
            linea('   %s ... corrector instalado' % sitio)
            if dominio in vistos:
                continue
            vistos.add(dominio)
            linea('   Probando envío de correo desde %s ...' % dominio)
            try:
                est, det = probar_envio(cliente, sitio, dominio, destino)
            except Exception as e:
                est, det = 'FALLO', 'se interrumpió, se reintenta al final'
                repesca.append((sitio, dominio))
                linea('      -> %s' % est)
                continue
            linea('      -> %s: %s' % (est, det))
            resultados.append((dominio, est, det))

        # segunda pasada con los que no respondieron a la primera
        if repesca:
            linea('\nSegunda pasada con los sitios que no respondieron...')
            hechos = {(d, est) for d, est, _ in resultados}
            for sitio, dominio in repesca:
                if dominio in vistos and any(r[0] == dominio and r[1] == 'OK' for r in resultados):
                    continue
                try:
                    ok = instalar_corrector(cliente, sitio)
                    est, det = ('FALLO', 'instalación sin confirmar')
                    if ok:
                        est, det = probar_envio(cliente, sitio, dominio, destino)
                    linea('   %s ... -> %s: %s' % (sitio, est, det))
                    if not any(r[0] == dominio for r in resultados):
                        resultados.append((dominio, est, det))
                except Exception as e:
                    linea('   %s ... ERROR persistente (%s)' % (sitio, str(e)[:60]))
                    if not any(r[0] == dominio for r in resultados):
                        resultados.append((dominio, 'ERROR', 'el servidor no respondió'))

        linea('\n' + '=' * 62)
        linea('  RESUMEN')
        linea('=' * 62)
        todo_ok = True
        for dominio, est, det in resultados:
            if est != 'OK':
                todo_ok = False
            linea('  %-28s %s   (%s)' % (dominio, est, det[:60]))
        linea('-' * 62)
        if todo_ok:
            linea('  TODO OK. Los correos de los formularios ya salen del servidor.')
        else:
            linea('  Hay sitios con problemas: haz captura de pantalla y envíala.')
        linea('')
        linea('  ÚLTIMO PASO (1 minuto):')
        linea('   - Revisa la bandeja del correo de prueba: debe llegar un')
        linea('     correo con asunto "[prueba] ..." (mira también SPAM).')
        if destino == TEST_DEFAULT:
            linea('   - La prueba fue a %s. Si quieres verla en TU' % TEST_DEFAULT)
            linea('     bandeja, ejecuta otra vez y escribe tu correo cuando pregunte.')
        linea('   - Prueba de verdad (opcional): llena un formulario de la web')
        linea('     como visitante SIN cuenta de WordPress, con un correo tipo')
        linea('     Gmail, y confirma que la notificación llega a la bandeja.')
        linea('')
        linea('  Haz captura de esta pantalla y envíala. ¡Listo!')
        linea('=' * 62)
    except Exception as e:
        linea('\n[ERROR] Algo se interrumpió: %s' % str(e)[:200])
        linea('No borraste nada. Haz captura de pantalla y envíala,')
        linea('y vuelve a ejecutar el script (se puede repetir sin problema).')
    finally:
        cliente.cerrar()

    if not auto:
        try:
            input('\nPulsa Enter para cerrar esta ventana...')
        except Exception:
            pass


if __name__ == '__main__':
    main()
