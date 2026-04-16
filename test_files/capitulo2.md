# Bases de Datos Distribuidas

## ¿Qué es una base de datos distribuida?

Una **base de datos distribuida** (BDD) es un conjunto de bases de datos relacionadas lógicamente que se distribuyen físicamente en múltiples nodos de una red. A diferencia de una base de datos centralizada, los datos no residen en un único servidor, sino que se almacenan y gestionan de forma coordinada en distintas ubicaciones geográficas o máquinas.

Este enfoque permite mejorar la **disponibilidad**, la **escalabilidad horizontal** y la **tolerancia a fallos**, a costa de una mayor complejidad en la gestión de la consistencia y las transacciones distribuidas.

---

## El Teorema CAP

Todo sistema de datos distribuido debe elegir entre tres propiedades, pero solo puede garantizar dos de ellas simultáneamente:

- **C — Consistencia** (*Consistency*): todos los nodos ven los mismos datos al mismo tiempo.
- **A — Disponibilidad** (*Availability*): cada petición recibe una respuesta, aunque no sea la más reciente.
- **P — Tolerancia a particiones** (*Partition tolerance*): el sistema sigue funcionando aunque falle la comunicación entre nodos.

> En la práctica, las particiones de red son inevitables, por lo que los sistemas modernos eligen entre **CP** (consistencia fuerte, como HBase o Zookeeper) o **AP** (alta disponibilidad, como Cassandra o CouchDB).

---

## Estrategias de distribución de datos

| Estrategia        | Descripción                                              | Ventaja principal          | Ejemplo de sistema   |
|-------------------|----------------------------------------------------------|----------------------------|----------------------|
| Replicación       | Copia de los mismos datos en varios nodos                | Alta disponibilidad         | PostgreSQL Streaming |
| Sharding          | Partición horizontal: cada nodo almacena un subconjunto  | Escalabilidad horizontal    | MongoDB, Cassandra   |
| Federación        | Bases de datos independientes por dominio funcional      | Autonomía por servicio      | Microservicios       |
| HTAP              | Combinación de carga transaccional y analítica           | Consultas en tiempo real    | TiDB, YugabyteDB     |

---

## Flujo de una escritura distribuida con quórum

El siguiente diagrama muestra cómo se propaga una escritura en un sistema de replicación con quórum (W=2, N=3):

```mermaid
flowchart TD
    Cliente["📝 Cliente"]
    Coord["🔀 Nodo Coordinador\n(recibe la escritura)"]
    N1["💾 Nodo Réplica 1"]
    N2["💾 Nodo Réplica 2"]
    N3["💾 Nodo Réplica 3"]
    Resp["✅ ACK al cliente\n(quórum W=2 alcanzado)"]

    Cliente -->|"PUT /usuarios/42"| Coord
    Coord -->|"Replica escritura"| N1
    Coord -->|"Replica escritura"| N2
    Coord -->|"Replica escritura"| N3
    N1 -->|"ACK"| Coord
    N2 -->|"ACK"| Coord
    N3 -.->|"ACK tardío\n(no bloquea)"| Coord
    Coord --> Resp
    Resp --> Cliente
```

---

## Modelo de datos: esquema relacional distribuido

El siguiente diagrama muestra las entidades principales de una plataforma de e-commerce distribuida y sus relaciones:

```mermaid
erDiagram
    CLIENTE {
        uuid id PK
        string nombre
        string email
        string region
        timestamp creado_en
    }
    PEDIDO {
        uuid id PK
        uuid cliente_id FK
        string estado
        decimal total
        timestamp fecha_pedido
    }
    LINEA_PEDIDO {
        uuid id PK
        uuid pedido_id FK
        uuid producto_id FK
        int cantidad
        decimal precio_unitario
    }
    PRODUCTO {
        uuid id PK
        string nombre
        string categoria
        decimal precio
        int stock
        string nodo_almacen
    }
    ALMACEN {
        uuid id PK
        string nombre
        string region
        string direccion
    }

    CLIENTE ||--o{ PEDIDO : "realiza"
    PEDIDO ||--|{ LINEA_PEDIDO : "contiene"
    LINEA_PEDIDO }o--|| PRODUCTO : "referencia"
    PRODUCTO }o--|| ALMACEN : "almacenado en"
```

---

## Consideraciones de consistencia eventual

En sistemas AP como Cassandra, los datos escritos en un nodo se propagan de forma asíncrona al resto. Esto implica que durante un breve período de tiempo dos clientes pueden leer valores distintos para el mismo registro.

Para mitigar esto se emplean técnicas como:

- **Vector clocks**: rastrean el historial de versiones por nodo.
- **Last-Write-Wins (LWW)**: la escritura más reciente (por timestamp) prevalece.
- **CRDTs** (*Conflict-free Replicated Data Types*): estructuras de datos diseñadas para converger automáticamente sin conflictos.

---

## Conclusión

Las bases de datos distribuidas son la columna vertebral de los sistemas modernos de alta disponibilidad. La elección entre consistencia y disponibilidad debe guiarse por los requisitos del negocio: un sistema bancario priorizará CP, mientras que una red social puede aceptar AP con consistencia eventual.
