#include "bsp_beep.h"
#include "tim.h"

/**
 * 设置蜂鸣器的状态
 * 1:开启蜂鸣器   0:关闭蜂鸣器
 */
void set_Beep_Status(uint8_t status)
{
	status ? HAL_TIMEx_PWMN_Start(&htim17, TIM_CHANNEL_1) : HAL_TIMEx_PWMN_Stop(&htim17, TIM_CHANNEL_1) ;
}

