#ifndef ESP8266_H 
#define ESP8266_H 

#include <stdio.h>
#include <string.h>
#include "usart.h"
#include <stdbool.h>
#include "bsp_lcd.h"

/* USER CODE BEGIN Private defines */
#define LED_4_ON  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET)
#define LED_4_OFF HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET)

#define LED_3_ON  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_1, GPIO_PIN_RESET)
#define LED_3_OFF HAL_GPIO_WritePin(GPIOB, GPIO_PIN_1, GPIO_PIN_SET)

#define LED_2_ON  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_2, GPIO_PIN_RESET)
#define LED_2_OFF HAL_GPIO_WritePin(GPIOB, GPIO_PIN_2, GPIO_PIN_SET)


#define  ESP8266_RST_L __HAL_UART_DISABLE_IT(&huart2,UART_IT_IDLE)
#define  ESP8266_RST_H __HAL_UART_ENABLE_IT(&huart2,UART_IT_IDLE)

#define User_ESP8266_SSID     "jmy"          					//wifi名
#define User_ESP8266_PWD    	"jmy200465"     	 					//wifi密码

#define User_ESP8266_TCPServer_IP     "10.231.173.152"   //服务器IP
#define User_ESP8266_TCPServer_PORT   "1883"      				//服务器端口号


//MQTT测试       
#define User_ESP8266_client_id    "JMYSTM32G035TEMPHUM"   				  //MQTTclientID 用于标志client身份  最长256字节      识别自身
#define User_ESP8266_username     "admin"									//用于登录 MQTT 服务器 的 username, 最长 64 字节	
#define User_ESP8266_password			"123456"        				//用于登录 MQTT 服务器 的 password, 最长 64 字节
#define User_ESP8266_MQTTServer_IP     "10.231.173.152"	  //MQTT本地服务器IP，EMQX本地服务器的IP 
#define User_ESP8266_MQTTServer_PORT   1883     					//服务器端口号
#define User_ESP8266_MQTTServer_Topic  "TopicRecv"    				//订阅MQTT主题   
#define User_ESP8266_MQTTServer_Subscriptions  "subscriptions"    				//订阅MQTT主题


//#define User_ESP8266_client_id    "k23u9Jp5DHY.MQtt-test-1|securemode=2\\,signmethod=hmacsha256\\,timestamp=1758632562885|"   				//MQTTclientID 用于标志client身份  最长256字节
//#define User_ESP8266_username     "MQtt-test-1&k23u9Jp5DHY"								//用于登录 MQTT 服务器 的 username, 最长 64 字节	
//#define User_ESP8266_password			"0e621c610782ec7f5cd00b0ac53cbed1d3a564479dc2fdf26ae79c756497a365"        				//用于登录 MQTT 服务器 的 password, 最长 64 字节
//#define User_ESP8266_MQTTServer_IP     "iot-06z00hznxnm5zw0.mqtt.iothub.aliyuncs.com"	//MQTT本地服务器IP，EMQX本地服务器的IP 
//#define User_ESP8266_MQTTServer_PORT   1883     					//服务器端口号
//#define User_ESP8266_MQTTServer_Topic  "/k23u9Jp5DHY/MQtt-test-2/user/update/error"    				//订阅MQTT主题
//#define User_ESP8266_MQTTServer_Topic  "/sys/k23u9Jp5DHY/MQtt-test-1/thing/event/property/post" 


typedef enum{
	STA,
  AP,
  STA_AP  
} ENUM_Net_ModeTypeDef;
 
typedef enum{
	 enumTCP,
	 enumUDP,
} ENUM_NetPro_TypeDef;
	
 
typedef enum{
	Multiple_ID_0 = 0,
	Multiple_ID_1 = 1,
	Multiple_ID_2 = 2,
	Multiple_ID_3 = 3,
	Multiple_ID_4 = 4,
	Single_ID_0 = 5,
} ENUM_ID_NO_TypeDef;
	
/* USER CODE END Private defines */

/* USER CODE BEGIN Prototypes */
_Bool cmdAT(char *cmdData,char *expReturn1,char *expReturn2,char *expReturn3, double timeout);
_Bool testAT( void );
_Bool ESP8266_DHCP_CUR (void);
_Bool ESP8266_Net_Mode_Choose ( ENUM_Net_ModeTypeDef enumMode );
_Bool ESP8266_JoinAP ( char * pSSID, char * pPassWord );
_Bool ESP8266_Enable_MultipleId ( FunctionalState enumEnUnvarnishTx );
_Bool ESP8266_Link_Server ( ENUM_NetPro_TypeDef enumE, char * ip, char * ComNum, ENUM_ID_NO_TypeDef id);
_Bool ESP8266_Read_IP(void);
_Bool ESP8266_UnvarnishSend ( void );
_Bool ESP8266_UnvarnishStop ( void );
_Bool ESP8266_Link_Close ( void );
bool ESP8266_MQTTUSERCFG(char * pClient_Id, char * pUserName,char * PassWord);
bool ESP8266_MQTTCONN(char * Ip, int Num);
bool ESP8266_MQTTSUB(char * Topic);
bool ESP8266_MQTTPUB(char * Topic,char *temp);
bool ESP8266_MQTTCLEAN(void);
bool MQTT_SendString(char * pTopic,char *temp2);
void ESP8266_STA_TCPClient_Test(void);
void ESP8266_STA_MQTTClient_Test(void);

#ifdef __cplusplus
extern "C" {
#endif
 
#define WIFI_SSID                "jmy"                //要连接的热点的名称
#define WIFI_PASSWORD            "jmy200465"           //要连接的热点的密钥
 
#define SERVER_IP                "10.231.173.152"      //要连接的服务器的 IP
#define SERVER_PORT              "1883"               //要连接的服务器的端口
#define LOCAL_PORT               "1883"               //要连接的服务器的端口
 
 
_Bool initEsp8266(void);  //初始化函数	
extern uint8_t StationIPV4[14];  // 存储本地IPv4
#ifdef __cplusplus
}
#endif

#endif
 

