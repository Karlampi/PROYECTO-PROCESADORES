/* ADC programming steps
	1. Enable clock for ADC and GPIO pins
	2. Make this analog input pin
	3. Turn on ADC
	4. Select proper sample time
	5. Wait for 1 us
	6. Start conversion
	7. Wait for the conversion to complete
	8. Read digital sample value
	9. Repeat step 6 for another reading
*/
#include <stm32f10x.h>
#include "delay.h"

void init_adc1_pin(void){
    // Habilitar reloj de GPIOA (bit 2) y ADC1 (bit 9) en APB2
    RCC->APB2ENR |= (1 << 2) | (1 << 9);

    // Configurar PA0 (bits [3:0]) y PA1 (bits [7:4]) como entrada analógica (0000)
    GPIOA->CRL &= ~(0xFFU);
}

void init_adc1(void){
    // 1. Ajustar prescaler del ADC a PCLK2 / 6 (72 MHz / 6 = 12 MHz, menor al límite de 14 MHz)
    RCC->CFGR &= ~(0x3U << 14);
    RCC->CFGR |=  (0x2U << 14);

    // 2. Tiempo de muestreo largo (239.5 ciclos = 0b111) en Canal 0 (PA0) y Canal 1 (PA1)
    //    Evita caídas de voltaje cuando conectemos el termistor del AMT1001
    ADC1->SMPR2 |= (0x07U << 0) | (0x07U << 3);

    // 3. Configurar secuencia regular de 2 conversiones: L = 1 en bits [23:20] de SQR1
    ADC1->SQR1 = (1U << 20);

    // 4. Orden de conversión en SQR3:
    //    1ra conversión (SQ1, bits [4:0]) -> Canal 0 (PA0: Humedad)
    //    2da conversión (SQ2, bits [9:5]) -> Canal 1 (PA1: Temperatura)
    ADC1->SQR3 = (0U << 0) | (1U << 5);

    // 5. Habilitar modo Scan (bit 8 de CR1) para recorrer la secuencia de 2 canales
    ADC1->CR1 = (1U << 8);

    // 6. Encender ADC (ADON), modo Continuo (CONT), peticiones DMA (bit 8) y disparo SWSTART
    ADC1->CR2 = (1U << 20) | (0x7U << 17) | (1U << 8) | (1U << 1) | (1U << 0);

    delay_ms(2);

    // 7. Calibración interna del ADC1
    ADC1->CR2 |= (1U << 3);          // RSTCAL: reiniciar registros de calibración
    while (ADC1->CR2 & (1U << 3));

    ADC1->CR2 |= (1U << 2);          // CAL: ejecutar calibración
    while (ADC1->CR2 & (1U << 2));
}