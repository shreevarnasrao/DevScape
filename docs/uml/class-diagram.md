# UML — Class Diagram

The core abstractions and how they relate. Interfaces (abstract classes)
are italicised; every arrow from a concrete class to an abstraction is where
polymorphism happens — the rest of the system only depends on the
abstractions.

```mermaid
classDiagram
    direction LR

    class NotificationChannel {
        <<abstract>>
        +String key
        +String label
        +recipient_for(Notification) String?
        +validate_recipient(String) String?
        +deliver(Notification, List~Provider~) DeliveryResult
    }

    class EmailChannel {
        +key = "email"
        +recipient_for() email column
        +validate_recipient() regex
    }
    class SmsChannel {
        +key = "sms"
        +recipient_for() phone column
        +validate_recipient() phone format
    }
    class PushChannel {
        +key = "push"
        +recipient_for() device token column
        +validate_recipient() token length
    }

    NotificationChannel <|-- EmailChannel
    NotificationChannel <|-- SmsChannel
    NotificationChannel <|-- PushChannel

    class Provider {
        <<abstract>>
        +String name
        +String channel
        +send(recipient, subject, body) DeliveryResult
    }
    class SimulatedProvider {
        <<abstract>>
        -failure_rate
        #_deliver_via_api(recipient, subject, body) String
    }
    class SendGridProvider
    class AmazonSesProvider
    class TwilioProvider
    class Msg91Provider
    class FcmProvider

    Provider <|-- SimulatedProvider
    SimulatedProvider <|-- SendGridProvider
    SimulatedProvider <|-- AmazonSesProvider
    SimulatedProvider <|-- TwilioProvider
    SimulatedProvider <|-- Msg91Provider
    SimulatedProvider <|-- FcmProvider

    class DeliveryResult {
        +bool success
        +String provider
        +String message_id
        +String error
    }
    Provider ..> DeliveryResult : produces

    NotificationChannel o-- Provider : tries in order (fallback)

    class NotificationType {
        <<abstract>>
        +String key
        +String label
        +default_context() Dict
        +build_content(Dict) (subject, body)
        +default_channels() List~String~
    }
    class OrderConfirmationNotification
    class PasswordResetNotification
    class PromotionalCampaignNotification
    class SecurityAlertNotification

    NotificationType <|-- OrderConfirmationNotification
    NotificationType <|-- PasswordResetNotification
    NotificationType <|-- PromotionalCampaignNotification
    NotificationType <|-- SecurityAlertNotification

    class Registry~T~ {
        +register(key, item)
        +get(key) T
        +all() List~T~
        +keys() List~String~
    }
    Registry~T~ o-- NotificationChannel : channel_registry
    Registry~T~ o-- NotificationType : type_registry
    Registry~T~ o-- Provider : provider_registry

    class NotificationService {
        +create(db, user_id, type_key, context, recipient, schedule) Notification
    }
    class PreferenceService {
        +get_matrix(db, user_id) Dict
        +enabled_channels(db, user_id, type_key) List~String~
        +update_for_type(db, user_id, type_key, channels) Dict
    }
    class Dispatcher {
        +dispatch(db, notification) Notification
        -_attempt_delivery(db, notification, delivery)
        -_providers_for(channel_key) List~Provider~
        -_aggregate_status(notification) String
    }

    NotificationService ..> Registry~T~ : resolves type + channels
    NotificationService ..> PreferenceService : consent check
    Dispatcher ..> Registry~T~ : channel + provider lookup
    Dispatcher ..> NotificationChannel : deliver()

    class NotificationRepository {
        +create(db, notification)
        +get(db, id) Notification?
        +list_all(db) List~Notification~
        +find_due(db, now) List~Notification~
        +save(db, notification)
    }
    class PreferenceRepository {
        +for_user(db, user_id)
        +replace_for_type(db, user_id, type, channels, all_keys)
    }
    class UserRepository {
        +get(db, id) User?
        +list_all(db)
        +create(db, **fields)
    }

    NotificationService ..> NotificationRepository
    NotificationService ..> UserRepository
    PreferenceService ..> PreferenceRepository
    Dispatcher ..> NotificationRepository

    class User {
        +String id
        +String name
        +String email
        +String phone
        +String device_token
    }
    class UserPreference {
        +String user_id
        +String notification_type
        +String channel
        +bool enabled
    }
    class Notification {
        +String id
        +String notification_type
        +String subject, body
        +String recipient_email/phone/device_token
        +DateTime scheduled_at
        +DateTime next_attempt_at
        +String status
    }
    class NotificationDelivery {
        +String channel
        +String provider
        +String status
        +int attempts
        +String last_error
    }

    User "1" -- "many" UserPreference
    User "1" -- "many" Notification
    Notification "1" -- "many" NotificationDelivery
    NotificationRepository ..> Notification
    PreferenceRepository ..> UserPreference
```

## Pattern summary

| Pattern | Where | Benefit |
|---|---|---|
| Strategy | `NotificationChannel` subclasses | The dispatcher sends without knowing the medium |
| Template Method | `NotificationChannel.deliver()` | Recipient validation, provider fallback and error reporting written once |
| Registry (Factory) | `registries.py` | New channels/types/providers join the system by registration, not by editing call sites — Open/Closed Principle |
| Repository | `repositories.py` | SQL isolated from business logic; DB swap is one-file |
| Service layer | `services/` | Orchestration separate from HTTP transport and persistence |
