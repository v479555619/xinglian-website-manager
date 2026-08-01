# -*- coding: utf-8 -*-
"""
邮件通知模块
负责在发现网站问题时发送邮件提醒
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime


class EmailNotifier:
    """邮件通知器"""

    def __init__(self, smtp_server='', smtp_port=465, email='', password='',
                 recipient='', use_ssl=True):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.email = email
        self.password = password
        self.recipient = recipient
        self.use_ssl = use_ssl

    def is_configured(self):
        """检查是否已配置邮件"""
        return bool(self.smtp_server and self.email and
                    self.password and self.recipient)

    def send_alert(self, customer_name, website_url, issues, check_time=None):
        """
        发送告警邮件
        :param customer_name: 客户名称
        :param website_url: 网站地址
        :param issues: 问题列表
        :param check_time: 检测时间
        """
        if not self.is_configured():
            return False, '邮件未配置'

        check_time = check_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        subject = f'【网站监控警报】{customer_name} 的网站发现问题 - 需要尽快处理'

        issues_html = ''
        for i, issue in enumerate(issues, 1):
            issues_html += f'<li style="margin-bottom:8px;padding:10px;background:#fef2f2;border-left:3px solid #ef4444;border-radius:4px;">{issue}</li>'

        body = f"""
        <html>
        <body style="font-family:'Microsoft YaHei','Segoe UI',Arial,sans-serif;background:#f8fafc;padding:20px;margin:0;">
        <div style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.1);">
            <div style="background:linear-gradient(135deg,#ef4444,#dc2626);padding:24px 32px;">
                <h1 style="color:#ffffff;margin:0;font-size:22px;">网站监控警报</h1>
                <p style="color:#fee2e2;margin:8px 0 0 0;font-size:14px;">检测到网站异常，需要尽快处理</p>
            </div>
            <div style="padding:32px;">
                <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
                    <tr>
                        <td style="padding:8px 0;color:#64748b;font-size:14px;width:100px;">客户名称</td>
                        <td style="padding:8px 0;color:#1e293b;font-size:14px;font-weight:600;">{customer_name}</td>
                    </tr>
                    <tr>
                        <td style="padding:8px 0;color:#64748b;font-size:14px;">网站地址</td>
                        <td style="padding:8px 0;color:#1e293b;font-size:14px;">
                            <a href="{website_url}" style="color:#3b82f6;text-decoration:none;">{website_url}</a>
                        </td>
                    </tr>
                    <tr>
                        <td style="padding:8px 0;color:#64748b;font-size:14px;">检测时间</td>
                        <td style="padding:8px 0;color:#1e293b;font-size:14px;">{check_time}</td>
                    </tr>
                </table>
                <h2 style="color:#1e293b;font-size:16px;margin:24px 0 12px 0;">发现问题：</h2>
                <ul style="list-style:none;padding:0;margin:0;">
                    {issues_html}
                </ul>
                <div style="margin-top:28px;padding:16px;background:#f1f5f9;border-radius:8px;">
                    <p style="color:#64748b;font-size:13px;margin:0;">
                        此邮件由网站监控系统自动发送，请尽快登录系统查看详情并处理相关问题。
                    </p>
                </div>
            </div>
        </div>
        </body>
        </html>
        """

        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = self.email
            msg['To'] = self.recipient
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'html', 'utf-8'))

            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, timeout=30)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30)
                server.starttls()

            server.login(self.email, self.password)
            server.sendmail(self.email, self.recipient, msg.as_string())
            server.quit()
            return True, '邮件发送成功'
        except Exception as e:
            return False, f'邮件发送失败：{str(e)}'

    def send_test(self):
        """发送测试邮件"""
        if not self.is_configured():
            return False, '邮件未配置'

        subject = '【网站监控系统】测试邮件'
        body = f"""
        <html>
        <body style="font-family:'Microsoft YaHei',Arial,sans-serif;background:#f8fafc;padding:20px;">
        <div style="max-width:500px;margin:0 auto;background:#fff;border-radius:12px;padding:32px;">
            <h1 style="color:#10b981;">测试邮件</h1>
            <p>如果您收到了这封邮件，说明邮件配置正确。</p>
            <p style="color:#64748b;font-size:13px;">发送时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        </body>
        </html>
        """
        try:
            msg = MIMEMultipart('alternative')
            msg['From'] = self.email
            msg['To'] = self.recipient
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'html', 'utf-8'))

            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, timeout=30)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30)
                server.starttls()

            server.login(self.email, self.password)
            server.sendmail(self.email, self.recipient, msg.as_string())
            server.quit()
            return True, '测试邮件发送成功'
        except Exception as e:
            return False, f'测试邮件发送失败：{str(e)}'
