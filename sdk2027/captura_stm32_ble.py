import asyncio
import csv
import os
from datetime import datetime
from bleak import BleakScanner, BleakClient

NOMBRE_DISPOSITIVO = "BMESensor"
CHAR_UART_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
ARCHIVO_CSV = "dataset_stm32.csv"

buffer_rx = ""

def inicializar_csv():
    archivo_nuevo = not os.path.exists(ARCHIVO_CSV)
    f = open(ARCHIVO_CSV, mode="a", newline="", encoding="utf-8")
    writer = csv.writer(f, delimiter=";")
    if archivo_nuevo:
        writer.writerow(["Hora", "Fecha", "Humedad", "Temp"])
        f.flush()
    return f, writer

def procesar_linea(linea: str, archivo_csv, writer):
    partes = linea.split(",")
    if len(partes) != 2:
        return
    try:
        hum = float(partes[0])
        temp = float(partes[1])
        ahora = datetime.now()
        hora = ahora.strftime("%H:%M:%S")
        fecha = ahora.strftime("%d-%m-%y")

        writer.writerow([hora, fecha, f"{hum:.2f}", f"{temp:.2f}"])
        archivo_csv.flush()
        print(f"{hora};{fecha};{hum:.2f};{temp:.2f}")
    except ValueError:
        pass

async def main():
    print(f"Buscando '{NOMBRE_DISPOSITIVO}' por Bluetooth BLE...")
    dispositivo = await BleakScanner.find_device_by_name(NOMBRE_DISPOSITIVO, timeout=10.0)

    if not dispositivo:
        print(f"No se encontró '{NOMBRE_DISPOSITIVO}'. Verifica que esté encendido y libre.")
        return

    archivo_csv, writer = inicializar_csv()
    print(f"Conectando a {dispositivo.name} ({dispositivo.address})...")

    try:
        async with BleakClient(dispositivo) as client:
            print(f"Guardando en '{ARCHIVO_CSV}' (Ctrl + C para detener):\n")
            print("Hora;Fecha;Humedad;Temp")

            char_rx = CHAR_UART_UUID
            for service in client.services:
                for char in service.characteristics:
                    if "notify" in char.properties and "ffe" in char.uuid:
                        char_rx = char.uuid

            def al_recibir(sender, data: bytearray):
                global buffer_rx
                buffer_rx += data.decode("utf-8", errors="ignore")
                while "\n" in buffer_rx:
                    linea, buffer_rx = buffer_rx.split("\n", 1)
                    linea = linea.strip()
                    if linea:
                        procesar_linea(linea, archivo_csv, writer)

            await client.start_notify(char_rx, al_recibir)

            while client.is_connected:
                await asyncio.sleep(0.5)
    finally:
        archivo_csv.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(f"\nCaptura finalizada. Archivo '{ARCHIVO_CSV}' listo.")
