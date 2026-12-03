#include <stm32f10x.h>
#include <math.h>
#include "leds.h"
#include "usart.h"
#include "dma.h"
#include "adc.h"
#include "delay.h"

#define ADC_BUFFER_SIZE 2
uint16_t adc_buffer[ADC_BUFFER_SIZE] = {0, 0};

// Envía un número con 2 decimales por USART1 sin usar sprintf
void usart1_send_fixed2(int32_t val_x100) {
    char buf[8];
    int i = 0;

    if (val_x100 < 0) {
        usart1_sendbyte('-');
        val_x100 = -val_x100;
    }

    int32_t entero = val_x100 / 100;
    int32_t dec    = val_x100 % 100;

    if (entero == 0) {
        usart1_sendbyte('0');
    } else {
        while (entero > 0 && i < 6) {
            buf[i++] = (char)((entero % 10) + '0');
            entero /= 10;
        }
        while (i > 0) {
            usart1_sendbyte((unsigned char)buf[--i]);
        }
    }

    usart1_sendbyte('.');
    usart1_sendbyte((unsigned char)((dec / 10) + '0'));
    usart1_sendbyte((unsigned char)((dec % 10) + '0'));
}

int main(void) {
    init_led_pin();
    init_usart1_pin();
    init_usart1();

    init_adc1_pin();
    init_adc1();
    init_dma1_adc(adc_buffer, ADC_BUFFER_SIZE);

    // Iniciar conversiones continuas del ADC1 (SWSTART)
    ADC1->CR2 |= (1U << 22);

    while (1) {
        // 1. Leer muestras actualizadas en SRAM por DMA1
        uint16_t raw_hum  = adc_buffer[0]; // PA0
        uint16_t raw_temp = adc_buffer[1]; // PA1

        // 2. Humedad Relativa (%HR * 100): 0V = 0%, 3.0V = 100%
        int32_t v_hum_mv = ((int32_t)raw_hum * 3300) / 4095;
        int32_t hum_x100 = (v_hum_mv * 10) / 3;
        if (hum_x100 > 10000) hum_x100 = 10000;
        if (hum_x100 < 0)     hum_x100 = 0;

        // 3. Temperatura (°C * 100): NTC 10k con pull-up 10k a 3.3V (Beta = 3950)
        if (raw_temp < 10)   raw_temp = 10;
        if (raw_temp > 4085) raw_temp = 4085;

        float r_ntc  = 10000.0f * ((float)raw_temp / (4095.0f - (float)raw_temp));
        float temp_k = 1.0f / ((1.0f / 298.15f) + (1.0f / 3950.0f) * logf(r_ntc / 10000.0f));
        float temp_c = temp_k - 273.15f;
        int32_t temp_x100 = (int32_t)(temp_c * 100.0f);

        // 4. Transmitir trama en orden exacto: "humedad,temperatura\r\n"
        usart1_send_fixed2(hum_x100);
        usart1_sendbyte(',');
        usart1_send_fixed2(temp_x100);
        usart1_sendstring("\r\n");

        // Destello en PC13 cada 1 segundo
        GPIOC->ODR &= ~(1U << 13);
        delay_ms(100);
        GPIOC->ODR |= (1U << 13);

        delay_ms(900);
    }
}