import logging
import random

FAIL_CHANCE = 0.2


class Result:
    def __init__(self, ok, message=""):
        self.ok = ok
        self.message = message


class Channel:
    def send(self, notification):
        raise NotImplementedError


class SendGridSender(Channel):
    def send(self, notification):
        logging.info("SendGrid sending email to %s", notification.email)
        print("[SendGrid] email to", notification.email)
        if not notification.email:
            return Result(False, "no email address")
        if random.random() < FAIL_CHANCE:
            return Result(False, "SendGrid mock error")
        return Result(True, "sent via sendgrid")


class SESSender(Channel):
    def send(self, notification):
        print("[SES] email to", notification.email)
        logging.info("SES sending email to %s", notification.email)
        if not notification.email:
            return Result(False, "no email address")
        if random.random() < FAIL_CHANCE:
            return Result(False, "SES mock error")
        return Result(True, "sent via ses")


class TwilioSender(Channel):
    def send(self, notification):
        logging.info("Twilio sms to %s", notification.phone)
        print("[Twilio] sms to", notification.phone)
        if not notification.phone:
            return Result(False, "no phone number")
        if random.random() < FAIL_CHANCE:
            return Result(False, "Twilio mock error")
        return Result(True, "sent via twilio")


class MSG91Sender(Channel):
    def send(self, notification):
        print("[MSG91] sms to", notification.phone)
        logging.info("MSG91 sms to %s", notification.phone)
        if not notification.phone:
            return Result(False, "no phone number")
        if random.random() < FAIL_CHANCE:
            return Result(False, "MSG91 mock error")
        return Result(True, "sent via msg91")


class FCMSender(Channel):
    def send(self, notification):
        logging.info("FCM push to %s", notification.device_token)
        print("[FCM] push to", notification.device_token)
        if not notification.device_token:
            return Result(False, "no device token")
        if random.random() < FAIL_CHANCE:
            return Result(False, "FCM mock error")
        return Result(True, "sent via fcm")


class SenderFactory:
    @staticmethod
    def get(channel, provider):
        if channel == "email" and provider == "sendgrid":
            return SendGridSender()
        elif channel == "email" and provider == "ses":
            return SESSender()
        elif channel == "sms" and provider == "twilio":
            return TwilioSender()
        elif channel == "sms" and provider == "msg91":
            return MSG91Sender()
        elif channel == "push" and provider == "fcm":
            return FCMSender()
        else:
            raise Exception("unknown sender: " + str(channel) + " " + str(provider))
