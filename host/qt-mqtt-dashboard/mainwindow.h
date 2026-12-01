#ifndef MAINWINDOW_H
#define MAINWINDOW_H

#include <QMainWindow>
#include<QtMqtt/qmqttclient.h>
#include<QtMqtt/qmqttsubscription.h>
#include<sstream>
#include<string>
#include<QtCharts>//表
#include<QChartView>//图
#include<QLineSeries>//线
QT_BEGIN_NAMESPACE
using namespace std;
namespace Ui { class MainWindow; }
QT_END_NAMESPACE

class MainWindow : public QMainWindow
{
    Q_OBJECT

public:
     void TempHum_init();//温湿度初始化 图表初始化
    void Light_init();//光照图表初始化 图表初始化
public:
    MainWindow(QWidget *parent = nullptr);
    ~MainWindow();

private slots:
    void on_pushButton_Connect_clicked();

    void on_pushButton_publish_clicked();

    void on_pushButton_sub_clicked();

    void  updateMessage(const QMqttMessage& msg);

    void on_pushButton_LED1_clicked();

    void on_pushButton_LED2_clicked();

    void on_pushButton_LED3_clicked();

    void on_pushButton_FAN_clicked();

    void on_pushButton_Beep_clicked();

    void on_pushButton_LOCK_clicked();

    void on_pushButton_clear_clicked();

private:
    Ui::MainWindow *ui;
    QMqttClient *m_client;
    QMqttSubscription *m_Sub;
    QChart *Temp_HumChart;//表
    QChartView* Temp_HumChartView;//温湿度图
    QLineSeries *Temp_Line;//温度曲线
    QLineSeries *Hum_Line;//湿度曲线
    //温湿度曲线 横坐标:时间 纵坐标 ：温度和湿度
    QValueAxis *Temp_y;
    QValueAxis *Hum_y;
    QDateTimeAxis *Temp_HumTime;
    QChart *Light_Chart;//光照的表
    QChartView *Light_ChartView;//光照的视图
    QLineSeries *Light_Line;//光照的线
    QValueAxis *Light_y;//光照的纵轴
    QDateTimeAxis *Light_Time;//光照的横轴
    void timerEvent(QTimerEvent *e);//重写timerEvent
    int timerId;//定义定时器id
    int timerData;
};
#endif // MAINWINDOW_H
