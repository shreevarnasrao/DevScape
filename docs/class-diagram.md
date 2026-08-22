# Class diagram

```mermaid
classDiagram
    class Channel {
        send(notification) Result
    }
    Channel <|-- SendGridSender
    Channel <|-- SESSender
    Channel <|-- TwilioSender
    Channel <|-- MSG91Sender
    Channel <|-- FCMSender

    class SenderFactory {
        get(channel, provider) Channel
    }
    SenderFactory --> Channel

    class Notification {
        id
        type
        recipient
        channels
        scheduled_time
        status
    }

    class UserPreference {
        user_id
        notification_type
        channel
        enabled
    }

    class User {
        id
        name
        email
        phone
    }
```
