import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ARCHIVO_CSV = "dataset_stm32.csv"

df = pd.read_csv(ARCHIVO_CSV, sep=";").dropna()
df["Humedad"] = pd.to_numeric(df["Humedad"], errors="coerce")
df["Temp"] = pd.to_numeric(df["Temp"], errors="coerce")
df = df.dropna()
df["FechaHora"] = pd.to_datetime(df["Fecha"] + " " + df["Hora"], format="%d-%m-%y %H:%M:%S")

print("\n--- Resumen Estadístico (STM32F103C8 + AMT1001) ---")
print(df[["Humedad", "Temp"]].describe().round(2))

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
fig.suptitle("Monitoreo Ambiental STM32F103C8 + AMT1001", fontsize=13, fontweight="bold")

ax1.plot(df["FechaHora"], df["Temp"], marker="o", markersize=4, color="#e63946", linewidth=1.8)
ax1.set_ylabel("Temperatura (°C)")
ax1.grid(True, linestyle="--", alpha=0.6)

ax2.plot(df["FechaHora"], df["Humedad"], marker="s", markersize=4, color="#1d3557", linewidth=1.8)
ax2.set_ylabel("Humedad Relativa (%)")
ax2.set_xlabel("Hora de registro (HH:MM:SS)")
ax2.grid(True, linestyle="--", alpha=0.6)

ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
fig.autofmt_xdate(rotation=35)

plt.tight_layout()
plt.savefig("grafica_stm32.png", dpi=300)
plt.show()
