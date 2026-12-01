#include "mainwindow.h"
#include "ui_mainwindow.h"
#include <QFile>
#include <QApplication>

void MainWindow::TempHum_init()
{
    Temp_HumChart=new QChart;
    Temp_HumChartView=new QChartView;
    Temp_Line =new QLineSeries;
    Hum_Line=new QLineSeries;
    Temp_y=new QValueAxis;
    Hum_y=new QValueAxis;
    Temp_HumTime=new QDateTimeAxis;

    Temp_HumChart->setTitle("温湿度曲线图");
    Temp_HumChart->setTheme(QChart::ChartThemeDark);   //深色皮肤配套：图表主题(纯外观)
    Temp_Line->setName("温度曲线(℃)");
    Hum_Line->setName("湿度曲线(%RH)");
    //线(设置名字，设置范围),轴(注意放到图的位置上下左右)添加到表 表(要设置名字)添加到视图 视图是用来显示的
    //表里添加折线 添加轴
    Temp_HumChart->addSeries(Temp_Line);
    Temp_HumChart->addSeries(Hum_Line);
    //给折线设置范围
    Temp_y->setRange(0,50);
    Hum_y->setRange(0,100);
    //表里添加轴
    Temp_HumChart->addAxis(Temp_y,Qt::AlignLeft);
    Temp_HumChart->addAxis(Hum_y,Qt::AlignRight);
    //获取当前时间
    Temp_HumTime->setFormat("hh::mm:ss");//配置成时分秒
    QDateTime t0=QDateTime::currentDateTime();
    t0.setSecsSinceEpoch(t0.toMSecsSinceEpoch());
    Temp_HumTime->setRange(t0.addSecs(-60),t0.addSecs(240));
    //添加时间轴
    Temp_HumChart->addAxis(Temp_HumTime,Qt::AlignBottom);

    Temp_Line->attachAxis(Temp_y);
    Temp_Line->attachAxis(Temp_HumTime);
    Hum_Line->attachAxis(Hum_y);
    Hum_Line->attachAxis(Temp_HumTime);

    // 图表背景透明
    Temp_HumChart->setBackgroundVisible(false);
    Temp_HumChart->setPlotAreaBackgroundVisible(false);
    Temp_HumChart->setBackgroundBrush(Qt::transparent);
    Temp_HumChart->setBackgroundRoundness(0);
    // 视图背景透明
    Temp_HumChartView->setStyleSheet(
                "background: transparent; border: none;"
                );
    Temp_HumChartView->setAttribute(Qt::WA_TranslucentBackground);
    Temp_HumChartView->setFrameShape(QFrame::NoFrame);
    Temp_HumChartView->setRenderHint(QPainter::Antialiasing);
    Temp_HumChartView->setChart(Temp_HumChart);
    //添加表到视图里
    Temp_HumChartView->setChart(Temp_HumChart);
    //将视图加入布局中
    ui->verticalLayout_Tem_Hum->addWidget(Temp_HumChartView);
}

void MainWindow::Light_init()
{
    Light_Chart=new QChart;
    Light_ChartView=new QChartView;
    Light_Line=new QLineSeries;
    Light_y=new QValueAxis;
    Light_Time=new QDateTimeAxis;

    Light_Line->setName("光照曲线(lux)");
    Light_Chart->setTitle("光照折线图");
    Light_Chart->setTheme(QChart::ChartThemeDark);   //深色皮肤配套：图表主题(纯外观)

    Light_y->setRange(0,3000);
    Light_Chart->addAxis(Light_y,Qt::AlignLeft);


    QDateTime t0=QDateTime::currentDateTime();
    t0.setSecsSinceEpoch(t0.toMSecsSinceEpoch());
    Light_Time->setFormat("hh:mm:ss");//配置成时分秒
    Light_Time->setRange(t0.addSecs(-60),t0.addSecs(240));
    Light_Chart->addAxis(Light_Time,Qt::AlignBottom);





    // 图表背景透明
    Light_Chart->setBackgroundVisible(false);
    Light_Chart->setPlotAreaBackgroundVisible(false);
    Light_Chart->setBackgroundBrush(Qt::transparent);
    Light_Chart->setBackgroundRoundness(0);

    Light_Chart->addSeries(Light_Line);
    Light_Line->attachAxis(Light_y);
    Light_Line->attachAxis(Light_Time);
    // 视图背景透明
    Light_ChartView->setStyleSheet(
                "background: transparent; border: none;"
                );
    Light_ChartView->setAttribute(Qt::WA_TranslucentBackground);
    Light_ChartView->setFrameShape(QFrame::NoFrame);
    Light_ChartView->setRenderHint(QPainter::Antialiasing);



    Light_ChartView->setChart(Light_Chart);
    ui->verticalLayout_Light->addWidget(Light_ChartView);
}

MainWindow::MainWindow(QWidget *parent)
    : QMainWindow(parent)
    , ui(new Ui::MainWindow)
{
    ui->setupUi(this);

    //载入界面皮肤(QSS)：只改变外观，不改动任何控件、布局与业务逻辑
    QFile qssFile(":/MyStyle.qss");
    if(qssFile.open(QFile::ReadOnly|QFile::Text))
    {
        qApp->setStyleSheet(QString::fromUtf8(qssFile.readAll()));
        qssFile.close();
    }

    m_client=new QMqttClient;
    m_client->setPort(1883);
    m_client->setHostname("127.0.0.1");
    m_client->setUsername("admin");
    m_client->setPassword("123456");

    TempHum_init();
    Light_init();

    timerId=startTimer(1000);//每隔15秒更新一次
    timerData=startTimer(1500);
}

MainWindow::~MainWindow()
{
    delete ui;
}


void MainWindow::on_pushButton_Connect_clicked()
{
    //connect 要和服务器连接
    //判断当前状态 断开就连接
    m_client->setPort(ui->spinBox_Port->value());
    m_client->setHostname(ui->lineEdit_Host->text());
    m_client->setUsername(ui->lineEdit_User->text());
    m_client->setPassword(ui->lineEdit_Password->text());
    if(m_client->state()==QMqttClient::Disconnected)
    {
        ui->pushButton_Connect->setText("disconnect");
        ui->lineEdit_Host->setEnabled(false);
        ui->lineEdit_User->setEnabled(false);
        ui->lineEdit_Password->setEnabled(false);
        ui->spinBox_Port->setEnabled(false);
        m_client->connectToHost();//去连接主机
    }
    else {
        ui->pushButton_Connect->setText("connect");
        ui->lineEdit_Host->setEnabled(true);
        ui->lineEdit_User->setEnabled(true);
        ui->lineEdit_Password->setEnabled(true);
        ui->spinBox_Port->setEnabled(true);
        m_client->disconnectFromHost();//从主机中断开
    }
}

void MainWindow::on_pushButton_publish_clicked()
{
    m_client->publish(ui->lineEdit_pub_topic->text(),
                      ui->lineEdit_pub_Message->text().toUtf8(),
                      ui->spinBox_3->value(),
                      false);
}

void MainWindow::on_pushButton_sub_clicked()
{
    m_Sub=m_client->subscribe(ui->lineEdit_sub_topic->text(),
                              ui->spinBox_sub_Qos->value());
    //参数1 主题 参数2qos 服务质量 0 1 2
    connect(m_Sub,&QMqttSubscription::messageReceived,
            this,&MainWindow::updateMessage);
}

void MainWindow::updateMessage(const QMqttMessage &msg)
{
    ui->lWidget_message->addItem(msg.payload());
    QString s;
    s=QVariant(msg.payload()).toString();
    QStringList list=s.split(",");
    if(list[0]=="temp")
    {
        ui->progressBar_temp->setValue(list[1].toDouble());
        if(list[1].toDouble()>=ui->spinBox_TMPYZ->value())
        {
            if(ui->pushButton_Beep->text()=="蜂鸣器ON"){
            m_client->publish(QString("TopicRecv"),
                              "BEEPON",
                              0,
                              false);
             ui->pushButton_Beep->setText("蜂鸣器OFF");
            }


            QDateTime t0=QDateTime::currentDateTime();
            t0.setSecsSinceEpoch(t0.toMSecsSinceEpoch());
            QString error=QString("温度超过%1℃ %2").arg(ui->progressBar_temp->value()).arg(t0.toString());
            ui->lWidget_ErrorLog->addItem(error);
        }
        else {
            m_client->publish(QString("TopicRecv"),
                              "BEEPOFF",
                              0,
                              false);
             ui->pushButton_Beep->setText("蜂鸣器ON");
        }

        if(list[2]=="hum")
        {
            ui->progressBar_hum->setValue(list[3].toDouble());
            if(list[3].toDouble()>ui->spinBox_HUMYZ->value()){
                QDateTime t0=QDateTime::currentDateTime();
                t0.setSecsSinceEpoch(t0.toMSecsSinceEpoch());
                QString error=QString("湿度超过%1 %2").arg(ui->progressBar_hum->value()).arg(t0.toString());
                ui->lWidget_ErrorLog->addItem(error);
            }
        }
    }
    if(list[0]=="light")
        ui->progressBar_light->setValue(list[1].toDouble());

}

void MainWindow::on_pushButton_LED1_clicked()
{
    if(ui->pushButton_LED1->text()=="灯一ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "LED1ON",
                          0,
                          false);

        ui->pushButton_LED1->setText("灯一OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "LED1OFF",
                          0,
                          false);

        ui->pushButton_LED1->setText("灯一ON");
    }
}


void MainWindow::on_pushButton_LED2_clicked()
{
    if(ui->pushButton_LED2->text()=="灯二ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "LED2ON",
                          0,
                          false);

        ui->pushButton_LED2->setText("灯二OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "LED2OFF",
                          0,
                          false);

        ui->pushButton_LED2->setText("灯二ON");
    }

}

void MainWindow::on_pushButton_LED3_clicked()
{
    if(ui->pushButton_LED3->text()=="灯三ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "LED3ON",
                          0,
                          false);

        ui->pushButton_LED3->setText("灯三OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "LED3OFF",
                          0,
                          false);

        ui->pushButton_LED3->setText("灯三ON");
    }
}

void MainWindow::on_pushButton_FAN_clicked()
{
    if(ui->pushButton_FAN->text()=="风扇ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "FANON",
                          0,
                          false);

        ui->pushButton_FAN->setText("风扇OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "FANOFF",
                          0,
                          false);

        ui->pushButton_FAN->setText("风扇ON");
    }
}

void MainWindow::on_pushButton_Beep_clicked()
{
    if(ui->pushButton_Beep->text()=="蜂鸣器ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "BEEPON",
                          0,
                          false);

        ui->pushButton_Beep->setText("蜂鸣器OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "BEEPOFF",
                          0,
                          false);

        ui->pushButton_Beep->setText("蜂鸣器ON");
    }
}

void MainWindow::on_pushButton_LOCK_clicked()
{
    if(ui->pushButton_LOCK->text()=="门锁ON")
    {
        m_client->publish(QString("TopicRecv"),
                          "LOCKON",
                          0,
                          false);

        ui->pushButton_LOCK->setText("门锁OFF");
    }
    else {
        m_client->publish(QString("TopicRecv"),
                          "LOCKOFF",
                          0,
                          false);

        ui->pushButton_LOCK->setText("门锁ON");
    }

}

void MainWindow::on_pushButton_clear_clicked()
{
    ui->lWidget_message->clear();
}

void MainWindow::timerEvent(QTimerEvent *e)
{
    //每隔15秒 图更新一次
    QDateTime t0 = QDateTime::currentDateTime();
    t0.setSecsSinceEpoch(t0.toSecsSinceEpoch());

    if(e->timerId()==timerId)
    {
       Temp_HumTime->setRange(t0.addSecs(-60),
                              t0.addSecs(240));//每隔15秒设置一下范围
        Light_Time->setRange(t0.addSecs(-60),
                             t0.addSecs(240));

    }
    else if (e->timerId()==timerData) {
        //往线上画点 温度 湿度 光照
        Temp_Line->append(t0.toMSecsSinceEpoch(),ui->progressBar_temp->value());
        Hum_Line->append(t0.toMSecsSinceEpoch(),ui->progressBar_hum->value());
        Light_Line->append(t0.toMSecsSinceEpoch(),ui->progressBar_light->value());
    }
}


















