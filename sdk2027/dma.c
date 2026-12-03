#include <stm32f10x.h>

volatile char adc_dma_complete = 0;

void init_dma1_adc(uint16_t* dest_buffer, uint16_t buffer_size){
    RCC->AHBENR |= (1 << 0); // Habilitar reloj de DMA1

    DMA1_Channel1->CCR &= ~(1 << 0); // Deshabilitar canal antes de configurar

    DMA1_Channel1->CPAR = (uint32_t)&(ADC1->DR); 
    DMA1_Channel1->CMAR = (uint32_t)dest_buffer;
    DMA1_Channel1->CNDTR = buffer_size;

    DMA1_Channel1->CCR = 0;

    // MSIZE = 16-bit (bit 10), PSIZE = 16-bit (bit 8), MINC = 1 (bit 7), CIRC = 1 (bit 5)
    DMA1_Channel1->CCR |= (1 << 10) | (1 << 8) | (1 << 7) | (1 << 5);

    DMA1_Channel1->CCR |= (1 << 0); // Habilitar canal 1
}
