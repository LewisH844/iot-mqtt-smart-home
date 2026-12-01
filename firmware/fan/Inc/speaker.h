#ifndef __SPEAKER_H_
#define __SPEAKER_H_

#include "tim.h"
#define SPEAKER_ON  HAL_TIMEx_PWMN_Start(&htim17,TIM_CHANNEL_1)  //开启蜂鸣器
#define SPEAKER_OFF HAL_TIMEx_PWMN_Stop(&htim17,TIM_CHANNEL_1)   //关闭蜂鸣器
 
//低音
#define DO0  262
#define RE0  294
#define MI0  330
#define FA0  349
#define SO0  392
#define LA0  440
#define SI0  494
//中音
#define DO1  523
#define RE1  587
#define MI1  659
#define FA1  698
#define SO1  784
#define LA1  880
#define SI1  988
//高音
#define DO2  1046
#define RE2  1175
#define MI2  1318
#define FA2  1397
#define SO2  1568
#define LA2  1760
#define SI2  1976
//T
#define T 2600

//设置自动重载周期计数值函数
void set_auto_reload(int fp);
    
//蜂鸣器初始化
void beep(int fp,int ms);


#endif