import os
import time
from datetime import datetime
from threading import Timer
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager

# === CONFIGURACIÓN: Carpetas → Grupos ===
carpetas_y_grupos = {
    r"C:\Users\OS\OneDrive - AGRICOLA VIñA VIEJA VIñA STA ISABEL SAC\Escritorio\ARCHIVOS GRUPOS\REPORTES GENERALES": "REPORTES GENERALES",
    r"C:\Users\OS\OneDrive - AGRICOLA VIñA VIEJA VIñA STA ISABEL SAC\Escritorio\ARCHIVOS GRUPOS\REPORTES DE COBRANZAS": "Comité de Cobranza",
    r"C:\Users\OS\OneDrive - AGRICOLA VIñA VIEJA VIñA STA ISABEL SAC\Escritorio\ARCHIVOS GRUPOS\REPORTES DE DESPACHO": "Viña Vieja",
}

# === PREPARAR SESIÓN DE WHATSAPP WEB ANTES DE MONITOREAR ===
def preparar_whatsapp_web():
    try:
        print("🟢 Iniciando WhatsApp Web para preparar sesión...")
        options = Options()
        options.add_argument(r"user-data-dir=C:\SeleniumProfile")
        options.add_argument("--profile-directory=Default")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        driver.get("https://web.whatsapp.com")

        WebDriverWait(driver, 60).until(
            EC.presence_of_element_located((By.XPATH, "//div[@contenteditable='true'][@data-tab='3']"))
        )
        print("✅ Sesión de WhatsApp iniciada correctamente. Esperando 10 segundos...")
        time.sleep(10)
        driver.quit()
        print("🛑 Sesión preliminar cerrada.")
    except Exception as e:
        print(f"❌ Error preparando WhatsApp Web: {e}")

# === FUNCIÓN DE ENVÍO DE ARCHIVOS POR WHATSAPP Y ELIMINACIÓN ===
def enviar_archivos_whatsapp(archivos, nombre_grupo):
    print(f"\n📂 Detectados archivos: {[os.path.basename(f) for f in archivos]}")
    try:
        archivos_validos = [
            f for f in archivos
            if os.path.exists(f)
            and not os.path.basename(f).startswith("~")
            and not f.lower().endswith(".tmp")
        ]

        if not archivos_validos:
            print("⚠ No hay archivos válidos para enviar.")
            return

        options = Options()
        options.add_argument(r"user-data-dir=C:\SeleniumProfile")
        options.add_argument("--profile-directory=Default")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        wait = WebDriverWait(driver, 30)
        driver.get("https://web.whatsapp.com")
        wait.until(EC.presence_of_element_located((By.XPATH, "//div[@contenteditable='true'][@data-tab='3']")))
        print("✅ WhatsApp Web cargado.")

        search = driver.find_element(By.XPATH, "//div[@contenteditable='true'][@data-tab='3']")
        search.click()
        time.sleep(1)
        search.send_keys(nombre_grupo)
        time.sleep(2)
        search.send_keys(Keys.ENTER)
        print(f"✅ Grupo '{nombre_grupo}' abierto.")

        # Alternativa para buscar el botón de adjuntar (+)
        try:
            boton_plus = wait.until(EC.presence_of_element_located(
                (By.XPATH, "//span[@data-icon='plus-rounded']")
            ))

            # Asegurarse de que el botón sea visible y hacer clic
            actions = ActionChains(driver)
            actions.move_to_element(boton_plus).click().perform()
            print("✅ Botón de adjuntar (+) encontrado y clickeado.")
        except Exception as e:
            print(f"⚠ No se pudo encontrar el botón '+'. Error: {e}")
            driver.quit()
            return

        time.sleep(1)
        file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
        file_input.send_keys("\n".join(archivos_validos))

        enviar_btn = wait.until(EC.element_to_be_clickable((
            By.XPATH,
            "//div[@role='button' and @aria-label='Enviar'] | //button[@aria-label='Enviar'] | //div[contains(@data-testid,'send')]"
        )))
        time.sleep(2)
        enviar_btn.click()
        print("✅ Archivos enviados correctamente.")

        print("⏳ Esperando que los archivos se suban antes de enviar el mensaje final...")
        time.sleep(5)

        mensaje_final = f"✅ Envío automático completado ({datetime.now().strftime('%d/%m/%Y')})"
        caja_mensaje = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@contenteditable='true'][@data-tab='10']")))
        caja_mensaje.click()
        caja_mensaje.send_keys(mensaje_final)
        caja_mensaje.send_keys(Keys.ENTER)
        print("✅ Mensaje final enviado.")

        time.sleep(15)
        driver.quit()

        for archivo in archivos_validos:
            try:
                os.remove(archivo)
                print(f"🗑 Archivo eliminado: {archivo}")
            except Exception as err:
                print(f"⚠ No se pudo eliminar: {archivo} - {err}")

    except Exception as e:
        print(f"❌ Error al enviar archivos: {e}")

# === CLASE OBSERVADORA CON TEMPORIZADOR REINICIABLE DE 20 SEGUNDOS ===
class WatcherHandler(FileSystemEventHandler):
    def __init__(self, grupo_por_carpeta):
        super().__init__()
        self.grupo_por_carpeta = grupo_por_carpeta
        self.buffer_archivos = {}
        self.timer = {}

    def manejar_envio(self, carpeta):
        archivos = self.buffer_archivos.pop(carpeta, [])
        self.timer.pop(carpeta, None)
        grupo_destino = self.grupo_por_carpeta.get(carpeta)

        if grupo_destino and archivos:
            print(f"📦 Archivos en buffer para enviar desde: {carpeta}")
            enviar_archivos_whatsapp(archivos, grupo_destino)
        elif not grupo_destino:
            print(f"⚠ No hay grupo configurado para la carpeta: {carpeta}")

    def reiniciar_timer(self, carpeta):
        if carpeta in self.timer:
            self.timer[carpeta].cancel()

        self.timer[carpeta] = Timer(20.0, self.manejar_envio, args=[carpeta])
        self.timer[carpeta].start()
        print(f"⏳ Temporizador reiniciado para: {carpeta}")

    def on_created(self, event):
        if not event.is_directory:
            carpeta = os.path.dirname(event.src_path)
            archivos = self.buffer_archivos.setdefault(carpeta, [])

            if event.src_path not in archivos:
                archivos.append(event.src_path)
                print(f"🆕 Archivo agregado al buffer: {event.src_path}")
            else:
                print(f"⚠ Archivo duplicado ignorado: {event.src_path}")

            self.reiniciar_timer(carpeta)

# === INICIAR OBSERVADOR ===
if __name__ == "__main__":
    preparar_whatsapp_web()

    print("👀 Monitoreando carpetas...")
    event_handler = WatcherHandler(grupo_por_carpeta=carpetas_y_grupos)
    observer = Observer()

    for carpeta, grupo in carpetas_y_grupos.items():
        if os.path.exists(carpeta):
            observer.schedule(event_handler, path=carpeta, recursive=False)
            print(f"🔍 Observando: {carpeta} → Grupo: {grupo}")
        else:
            print(f"⚠ Carpeta no encontrada: {carpeta}")

    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
