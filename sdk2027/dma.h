#ifndef DMA_H
#define DMA_H

#include <stm32f10x.h>

// 1. Declaración externa de la bandera de interrupción
// La palabra 'extern' le dice al compilador: "Esta variable existe físicamente 
// en algún archivo .c (dma.c), solo te aviso para que el main.c la pueda leer".
extern volatile char adc_dma_complete;

// 2. Prototipo de la función de inicialización
// Recibe un puntero a entero de 16 bits (la dirección base de tu arreglo) 
// y el tamaño del búfer.
void init_dma1_adc(uint16_t* dest_buffer, uint16_t buffer_size);

#endif /* DMA_H */