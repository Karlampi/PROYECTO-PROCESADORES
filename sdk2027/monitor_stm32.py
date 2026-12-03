import tkinter as tk
from tkinter import ttk, messagebox
import threading
import asyncio
import queue
import csv
import os
from datetime import datetime

import serial
import serial.tools.list_ports
from bleak import BleakScanner, BleakClient

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

NOMBRE_BLE = "BMESensor"
CHAR_UART_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
ARCHIVO_CSV = "dataset_stm32.csv"
ARCHIVO_PNG = "grafica_stm32.png"


class MonitorSTM32App:
    def __init__(self, root):
        self.root = root
        self.root.title("Telemetría Ambiental en Tiempo Real - STM32F103C8")
        self.root.geometry("1150x720")
        self.root.configure(bg="#f4f6f9")

        self.ejecutando = False
        self.cola_datos = queue.Queue()
        self.etiquetas_hora = []
        self.datos_hum = []
        self.datos_temp = []

        self._construir_interfaz()
        self.actualizar_puertos()
        self.root.after(300, self.procesar_cola_ui)

    def _construir_interfaz(self):
        # --- Barra superior de control ---
        top = tk.Frame(self.root, bg="#1d3557", padx=12, pady=10)
        top.pack(fill=tk.X)

        tk.Label(top, text="Modo:", bg="#1d3557", fg="white", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
        self.modo_var = tk.StringVar(value="BLE")
        ttk.Radiobutton(top, text="Bluetooth BLE (BMESensor)", variable=self.modo_var, value="BLE").pack(side=tk.LEFT, padx=6)
        ttk.Radiobutton(top, text="Serial USB (FT232RL)", variable=self.modo_var, value="SERIAL").pack(side=tk.LEFT, padx=6)

        self.combo_com = ttk.Combobox(top, width=10, state="readonly")
        self.combo_com.pack(side=tk.LEFT, padx=(8, 2))
        tk.Button(top, text="↻", command=self.actualizar_puertos, width=3).pack(side=tk.LEFT, padx=(0, 12))

        self.btn_iniciar = tk.Button(
            top, text="▶ Conectar e Iniciar", bg="#2a9d8f", fg="white",
            font=("Segoe UI", 10, "bold"), relief=tk.FLAT, padx=12, command=self.alternar_conexion
        )
        self.btn_iniciar.pack(side=tk.LEFT, padx=4)

        tk.Button(
            top, text="🗑 Nuevo CSV", bg="#e9c46a", fg="#1d3557",
            font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, command=self.reiniciar_datos
        ).pack(side=tk.LEFT, padx=4)

        tk.Button(
            top, text="💾 Guardar Gráfica PNG", bg="#457b9d", fg="white",
            font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, command=self.guardar_png
        ).pack(side=tk.LEFT, padx=4)

        self.lbl_estado = tk.Label(top, text="● Desconectado", bg="#1d3557", fg="#ffb703", font=("Segoe UI", 10, "bold"))
        self.lbl_estado.pack(side=tk.RIGHT, padx=8)

        # --- Tarjetas de indicadores en tiempo real ---
        cards = tk.Frame(self.root, bg="#f4f6f9", pady=8, padx=12)
        cards.pack(fill=tk.X)

        # Tarjeta Temperatura
        f_temp = tk.Frame(cards, bg="white", bd=1, relief=tk.SOLID, padx=16, pady=8)
        f_temp.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        tk.Label(f_temp, text="TEMPERATURA ACTUAL", bg="white", fg="#6c757d", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.lbl_temp = tk.Label(f_temp, text="--.-- °C", bg="white", fg="#e63946", font=("Segoe UI", 24, "bold"))
        self.lbl_temp.pack(anchor="w")
        self.lbl_temp_stats = tk.Label(f_temp, text="Mín: --  |  Prom: --  |  Máx: --", bg="white", fg="#495057", font=("Segoe UI", 9))
        self.lbl_temp_stats.pack(anchor="w")

        # Tarjeta Humedad
        f_hum = tk.Frame(cards, bg="white", bd=1, relief=tk.SOLID, padx=16, pady=8)
        f_hum.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        tk.Label(f_hum, text="HUMEDAD RELATIVA ACTUAL", bg="white", fg="#6c757d", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.lbl_hum = tk.Label(f_hum, text="--.-- %", bg="white", fg="#1d3557", font=("Segoe UI", 24, "bold"))
        self.lbl_hum.pack(anchor="w")
        self.lbl_hum_stats = tk.Label(f_hum, text="Mín: --  |  Prom: --  |  Máx: --", bg="white", fg="#495057", font=("Segoe UI", 9))
        self.lbl_hum_stats.pack(anchor="w")

        # Tarjeta Archivo CSV
        f_info = tk.Frame(cards, bg="white", bd=1, relief=tk.SOLID, padx=16, pady=8)
        f_info.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))
        tk.Label(f_info, text="REGISTRO CSV (Hora;Fecha;Humedad;Temp)", bg="white", fg="#6c757d", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.lbl_muestras = tk.Label(f_info, text="0 muestras", bg="white", fg="#2a9d8f", font=("Segoe UI", 22, "bold"))
        self.lbl_muestras.pack(anchor="w")
        self.lbl_ultima_hora = tk.Label(f_info, text=f"Archivo: {ARCHIVO_CSV}", bg="white", fg="#495057", font=("Segoe UI", 9))
        self.lbl_ultima_hora.pack(anchor="w")

        # --- Panel central dividido: Gráficas (izquierda) + Tabla CSV en vivo (derecha) ---
        cuerpo = tk.Frame(self.root, bg="#f4f6f9", padx=12, pady=4)
        cuerpo.pack(fill=tk.BOTH, expand=True)

        panel_graf = tk.Frame(cuerpo, bg="white", bd=1, relief=tk.SOLID)
        panel_graf.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))

        self.fig = Figure(figsize=(7.2, 4.8), dpi=100)
        self.ax1 = self.fig.add_subplot(211)
        self.ax2 = self.fig.add_subplot(212, sharex=self.ax1)
        self.fig.subplots_adjust(hspace=0.32, left=0.10, right=0.96, top=0.93, bottom=0.14)

        self.linea_temp, = self.ax1.plot([], [], marker="o", markersize=4, color="#e63946", linewidth=1.8)
        self.ax1.set_title("Evolución en Tiempo Real - STM32F103C8", fontsize=11, fontweight="bold")
        self.ax1.set_ylabel("Temperatura (°C)")
        self.ax1.grid(True, linestyle="--", alpha=0.6)

        self.linea_hum, = self.ax2.plot([], [], marker="s", markersize=4, color="#1d3557", linewidth=1.8)
        self.ax2.set_ylabel("Humedad (%)")
        self.ax2.set_xlabel("Muestra / Hora de registro")
        self.ax2.grid(True, linestyle="--", alpha=0.6)

        self.canvas = FigureCanvasTkAgg(self.fig, master=panel_graf)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Tabla derecha con registros del CSV
        panel_tabla = tk.Frame(cuerpo, bg="white", bd=1, relief=tk.SOLID, width=320)
        panel_tabla.pack(side=tk.RIGHT, fill=tk.Y)
        panel_tabla.pack_propagate(False)

        tk.Label(panel_tabla, text="Datos Guardados en CSV", bg="#e9ecef", fg="#1d3557", font=("Segoe UI", 10, "bold"), pady=6).pack(fill=tk.X)

        cols = ("Hora", "Fecha", "Humedad", "Temp")
        self.tabla = ttk.Treeview(panel_tabla, columns=cols, show="headings", height=20)
        for c, w in zip(cols, (72, 72, 75, 75)):
            self.tabla.heading(c, text=c)
            self.tabla.column(c, width=w, anchor="center")
        self.tabla.pack(fill=tk.BOTH, expand=True)

    def actualizar_puertos(self):
        puertos = [p.device for p in serial.tools.list_ports.comports()]
        self.combo_com["values"] = puertos
        if puertos:
            self.combo_com.current(0)

    def alternar_conexion(self):
        if not self.ejecutando:
            self.ejecutando = True
            self.btn_iniciar.config(text="⏹ Detener", bg="#e63946")
            if self.modo_var.get() == "BLE":
                self.lbl_estado.config(text=f"● Buscando {NOMBRE_BLE}...", fg="#ffb703")
                threading.Thread(target=self._hilo_ble, daemon=True).start()
            else:
                puerto = self.combo_com.get()
                if not puerto:
                    messagebox.showwarning("Puerto COM", "Selecciona un puerto COM válido (FT232RL).")
                    self.detener_conexion()
                    return
                self.lbl_estado.config(text=f"● Conectando {puerto}...", fg="#ffb703")
                threading.Thread(target=self._hilo_serial, args=(puerto,), daemon=True).start()
        else:
            self.detener_conexion()

    def detener_conexion(self):
        self.ejecutando = False
        self.btn_iniciar.config(text="▶ Conectar e Iniciar", bg="#2a9d8f")
        self.lbl_estado.config(text="● Desconectado", fg="#ffb703")

    def reiniciar_datos(self):
        if os.path.exists(ARCHIVO_CSV):
            try:
                os.remove(ARCHIVO_CSV)
            except OSError:
                pass
        self.etiquetas_hora.clear()
        self.datos_hum.clear()
        self.datos_temp.clear()
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self.lbl_temp.config(text="--.-- °C")
        self.lbl_hum.config(text="--.-- %")
        self.lbl_temp_stats.config(text="Mín: --  |  Prom: --  |  Máx: --")
        self.lbl_hum_stats.config(text="Mín: --  |  Prom: --  |  Máx: --")
        self.lbl_muestras.config(text="0 muestras")
        self.linea_temp.set_data([], [])
        self.linea_hum.set_data([], [])
        self.canvas.draw_idle()

    def guardar_png(self):
        self.fig.savefig(ARCHIVO_PNG, dpi=300)
        messagebox.showinfo("Gráfica exportada", f"Imagen guardada correctamente como:\n{ARCHIVO_PNG}")

    def _registrar_linea(self, linea: str):
        partes = linea.strip().split(",")
        if len(partes) != 2:
            return
        try:
            hum = float(partes[0])
            temp = float(partes[1])
            ahora = datetime.now()
            hora = ahora.strftime("%H:%M:%S")
            fecha = ahora.strftime("%d-%m-%y")

            nuevo = not os.path.exists(ARCHIVO_CSV) or os.path.getsize(ARCHIVO_CSV) == 0
            with open(ARCHIVO_CSV, mode="a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                if nuevo:
                    writer.writerow(["Hora", "Fecha", "Humedad", "Temp"])
                writer.writerow([hora, fecha, f"{hum:.2f}", f"{temp:.2f}"])

            self.cola_datos.put((hora, fecha, hum, temp))
        except ValueError:
            pass

    def _hilo_serial(self, puerto):
        try:
            with serial.Serial(puerto, 9600, timeout=1) as ser:
                self.root.after(0, lambda: self.lbl_estado.config(text=f"● Conectado ({puerto})", fg="#80ed99"))
                while self.ejecutando:
                    linea = ser.readline().decode("utf-8", errors="ignore")
                    if linea:
                        self._registrar_linea(linea)
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error Serial", str(e)))
        finally:
            self.root.after(0, self.detener_conexion)

    def _hilo_ble(self):
        async def tarea_ble():
            dispositivo = await BleakScanner.find_device_by_name(NOMBRE_BLE, timeout=10.0)
            if not dispositivo:
                self.root.after(0, lambda: messagebox.showwarning("BLE", f"No se encontró '{NOMBRE_BLE}'. Verifica que no esté conectado al celular."))
                return

            async with BleakClient(dispositivo) as client:
                self.root.after(0, lambda: self.lbl_estado.config(text=f"● Conectado ({NOMBRE_BLE})", fg="#80ed99"))
                char_rx = CHAR_UART_UUID
                for s in client.services:
                    for c in s.characteristics:
                        if "notify" in c.properties and "ffe" in c.uuid:
                            char_rx = c.uuid

                buffer = ""

                def callback(sender, data: bytearray):
                    nonlocal buffer
                    buffer += data.decode("utf-8", errors="ignore")
                    while "\n" in buffer:
                        linea, buffer = buffer.split("\n", 1)
                        if linea.strip():
                            self._registrar_linea(linea)

                await client.start_notify(char_rx, callback)
                while self.ejecutando and client.is_connected:
                    await asyncio.sleep(0.2)

        try:
            asyncio.run(tarea_ble())
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error BLE", str(e)))
        finally:
            self.root.after(0, self.detener_conexion)

    def procesar_cola_ui(self):
        hubo_cambios = False
        while not self.cola_datos.empty():
            hora, fecha, hum, temp = self.cola_datos.get()
            self.etiquetas_hora.append(hora)
            self.datos_hum.append(hum)
            self.datos_temp.append(temp)

            self.tabla.insert("", 0, values=(hora, fecha, f"{hum:.2f}", f"{temp:.2f}"))
            hubo_cambios = True

        if hubo_cambios:
            t_act = self.datos_temp[-1]
            h_act = self.datos_hum[-1]
            n = len(self.datos_temp)

            self.lbl_temp.config(text=f"{t_act:.2f} °C")
            self.lbl_hum.config(text=f"{h_act:.2f} %")
            self.lbl_muestras.config(text=f"{n} muestras")
            self.lbl_ultima_hora.config(text=f"Último envío: {self.etiquetas_hora[-1]} -> {ARCHIVO_CSV}")

            self.lbl_temp_stats.config(
                text=f"Mín: {min(self.datos_temp):.2f} °C  |  Prom: {sum(self.datos_temp)/n:.2f} °C  |  Máx: {max(self.datos_temp):.2f} °C"
            )
            self.lbl_hum_stats.config(
                text=f"Mín: {min(self.datos_hum):.2f} %  |  Prom: {sum(self.datos_hum)/n:.2f} %  |  Máx: {max(self.datos_hum):.2f} %"
            )

            ejex = list(range(1, n + 1))
            self.linea_temp.set_data(ejex, self.datos_temp)
            self.linea_hum.set_data(ejex, self.datos_hum)

            self.ax1.relim()
            self.ax1.autoscale_view()
            self.ax2.relim()
            self.ax2.autoscale_view()

            # Mostrar marcas de hora en el eje X
            paso = max(1, n // 6)
            ticks = ejex[::paso]
            labels = [self.etiquetas_hora[i - 1] for i in ticks]
            self.ax2.set_xticks(ticks)
            self.ax2.set_xticklabels(labels, rotation=25)

            self.canvas.draw_idle()

        self.root.after(300, self.procesar_cola_ui)


if __name__ == "__main__":
    ventana = tk.Tk()
    app = MonitorSTM32App(ventana)
    ventana.mainloop()
