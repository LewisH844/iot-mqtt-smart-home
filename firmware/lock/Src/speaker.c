#include "speaker.h"

//设置自动重载周期计数值函数
void set_auto_reload(int fp)
{
    //频率 = 系统提供的主频 / (分频值+1) / 自动重载周期计数值
    // 自动重载周期计数值 = 系统提供的主频 / (分频值+1) / fp
    int period = SystemCoreClock / (htim17.Init.Prescaler + 1) / fp; //计算自动重载周期计数值
    __HAL_TIM_SetAutoreload(&htim17,period); //设置自动重载周期计数值
}
    
//蜂鸣器初始化
void beep(int fp,int ms)
{
    set_auto_reload(fp); //设置自动重载周期计数值
    SPEAKER_ON; //开启蜂鸣器
    HAL_Delay(ms);  //延时时间
    SPEAKER_OFF; //关闭蜂鸣器
}
//定义结构体
struct music{
    int fp;
    int ms;
};
//初始化结构体
struct music music[] = {{DO1,T/8},{RE1,T/8},{MI1,T/8},{DO1,T/8},
                                                {DO1,T/8},{RE1,T/8},{MI1,T/8},{DO1,T/8},
                                                {MI1,T/8},{FA1,T/8},{SO1,T/4},
                                                {MI1,T/8},{FA1,T/8},{SO1,T/4}
                                            };

																						
																						
																						
																						