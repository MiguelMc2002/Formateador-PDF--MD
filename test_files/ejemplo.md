# Guía de Arquitectura de Microservicios

## Introducción

Los **microservicios** son un enfoque arquitectónico en el que una aplicación se estructura como una colección de servicios pequeños e independientes. Cada servicio se ejecuta en su propio proceso y se comunica mediante mecanismos ligeros, habitualmente una API HTTP.

Este documento describe los principios, componentes y flujos de comunicación de una arquitectura de microservicios moderna.

---

## Principios Fundamentales

### 1. Responsabilidad Única

Cada microservicio debe tener **una única responsabilidad** claramente definida. Esto facilita el mantenimiento, las pruebas y el despliegue independiente.

### 2. Despliegue Independiente

Los servicios deben poder desplegarse de forma individual sin afectar al resto del sistema.

### 3. Descentralización

Tanto los datos como la lógica de negocio se distribuyen entre los servicios, evitando puntos únicos de fallo.

---

## Componentes del Sistema

La siguiente tabla resume los principales servicios de la plataforma:

| Servicio           | Puerto | Responsabilidad                        | Tecnología        |
|--------------------|--------|----------------------------------------|-------------------|
| API Gateway        | 8080   | Punto de entrada único, enrutamiento   | Nginx / Kong      |
| Auth Service       | 8081   | Autenticación y autorización (JWT)     | Python / FastAPI  |
| User Service       | 8082   | Gestión de usuarios y perfiles         | Node.js / Express |
| Order Service      | 8083   | Creación y seguimiento de pedidos      | Java / Spring     |
| Notification Svc   | 8084   | Envío de emails y push notifications   | Go                |
| Database           | 5432   | Persistencia relacional                | PostgreSQL        |

---

## Flujo General de la Arquitectura

El siguiente diagrama muestra cómo interactúan los componentes principales del sistema:

```mermaid
flowchart TD
    Cliente["👤 Cliente\n(Web / Móvil)"]
    GW["🔀 API Gateway\n:8080"]
    Auth["🔐 Auth Service\n:8081"]
    Users["👥 User Service\n:8082"]
    Orders["📦 Order Service\n:8083"]
    Notif["🔔 Notification Service\n:8084"]
    DB_Auth[("PostgreSQL\nauth_db")]
    DB_Users[("PostgreSQL\nusers_db")]
    DB_Orders[("PostgreSQL\norders_db")]
    Queue["📨 Message Broker\n(RabbitMQ)"]

    Cliente -->|HTTPS| GW
    GW -->|Valida token| Auth
    GW -->|/users/*| Users
    GW -->|/orders/*| Orders
    Auth --- DB_Auth
    Users --- DB_Users
    Orders --- DB_Orders
    Orders -->|Publica evento| Queue
    Queue -->|Consume evento| Notif
```

---

## Flujo de Autenticación

A continuación se muestra la secuencia detallada de una solicitud autenticada:

```mermaid
sequenceDiagram
    actor U as Usuario
    participant GW as API Gateway
    participant AS as Auth Service
    participant US as User Service
    participant DB as Base de Datos

    U->>GW: POST /login {email, password}
    GW->>AS: Reenvía credenciales
    AS->>DB: Consulta usuario por email
    DB-->>AS: Datos del usuario
    AS-->>GW: JWT (access_token + refresh_token)
    GW-->>U: 200 OK {access_token}

    Note over U,GW: Solicitud autenticada posterior

    U->>GW: GET /users/me (Bearer token)
    GW->>AS: Verifica token
    AS-->>GW: Token válido, user_id=42
    GW->>US: GET /users/42
    US->>DB: SELECT * FROM users WHERE id=42
    DB-->>US: Registro del usuario
    US-->>GW: {id, nombre, email, rol}
    GW-->>U: 200 OK {perfil completo}
```

---

## Ejemplo de Configuración

El servicio de autenticación se configura mediante variables de entorno:

```python
# auth_service/config.py
import os
from dataclasses import dataclass

@dataclass
class Settings:
    secret_key: str = os.getenv("JWT_SECRET", "changeme")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql://user:pass@localhost:5432/auth_db"
    )

settings = Settings()
```

---

## Buenas Prácticas

- **Versionado de APIs**: Prefija siempre las rutas con `/v1/`, `/v2/`, etc.
- **Health checks**: Expón un endpoint `/health` en cada servicio.
- **Trazabilidad**: Propaga un `X-Request-ID` en todas las llamadas entre servicios.
- **Circuit Breaker**: Usa patrones como Hystrix o Resilience4j para gestionar fallos en cascada.

> **Nota importante:** Nunca compartas el `JWT_SECRET` en repositorios públicos.
> Usa un gestor de secretos como HashiCorp Vault o AWS Secrets Manager en producción.

---

## Conclusión

Una arquitectura de microservicios bien diseñada permite **escalar** componentes individualmente, **desplegar** con mayor frecuencia y **aislar** fallos. Sin embargo, introduce complejidad operacional que debe gestionarse con herramientas adecuadas de orquestación (Kubernetes), observabilidad (Prometheus + Grafana) y mensajería (RabbitMQ / Kafka).
