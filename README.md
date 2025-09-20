## **Animal Service: MSA API 설정 가이드 및 아키텍처 설명**

### **1. 프로젝트 개요**

본 프로젝트는 사용자의 활동을 기록하고 규칙에 따라 보상을 지급하는 시스템을 마이크로서비스 아키텍처(MSA)로 구현한 API 서비스입니다. 각 서비스는 독립적으로 개발, 배포, 확장이 가능하도록 설계되었으며, 서비스 간의 통신은 이벤트 기반 아키텍처를 통해 느슨한 결합(Loose Coupling)을 유지합니다.

- **주요 기술 스택:** FastAPI, Docker, PostgreSQL, RabbitMQ, SQLAlchemy, Alembic, Pydantic

### **2. 프로젝트 아키텍처**

본 프로젝트는 여러 기술적 과제를 해결하기 위해 다음과 같은 아키텍처 패턴을 적용했습니다.

#### **2.1. 마이크로서비스 구성**

시스템은 역할과 책임에 따라 4개의 독립적인 서비스로 구성됩니다.

- **API Gateway (Nginx):** 모든 외부 요청을 받는 단일 진입점입니다. 요청 경로에 따라 적절한 내부 서비스로 요청을 라우팅하고, 인증이 필요한 API에 대해 `auth-service`를 통해 일관된 인증 처리를 수행합니다.
- **Auth Service:** 사용자 회원가입, 로그인, JWT 토큰 발급 및 검증 등 인증과 관련된 모든 책임을 가집니다.
- **Activity Service:** 사용자의 활동(예: 봉사활동, 동물 입양)을 생성하고 기록하는 책임을 집니다. 활동이 생성되면 RabbitMQ를 통해 이벤트를 발행합니다.
- **Reward Service:** `activity-service`가 발행한 이벤트를 구독하여 자신의 데이터베이스에 활동 로그를 저장합니다. 사용자의 보상 자격 확인 및 지급 요청 처리를 책임집니다.

#### **2.2. 비동기 통신: 이벤트 기반 아키텍처**

서비스 간의 직접적인 API 호출(동기 통신) 대신, **RabbitMQ**를 메시지 브로커로 사용하는 **이벤트 기반 아키텍처**를 채택했습니다.

- **동작 방식:** `activity-service`에서 활동이 생성되면, `activity.created` 이벤트를 RabbitMQ에 발행(Publish)합니다. `reward-service`는 이 이벤트를 구독(Consume)하여 자신의 DB에 활동 로그를 기록합니다.
- **장점:** `activity-service`에 장애가 발생하더라도 `reward-service`는 기존에 저장된 로그를 바탕으로 보상 조회 및 지급 기능을 정상적으로 수행할 수 있습니다. 이처럼 서비스 간의 의존성을 제거하여 시스템 전체의 **안정성과 확장성**을 크게 향상시킵니다.

#### **2.3. 데이터베이스 전략: 스키마 단위 분리 (Schema-per-service)**

모든 서비스는 단일 PostgreSQL 인스턴스를 공유하지만, 각 서비스는 \*\*독립된 스키마(`auth`, `activity`, `reward`)\*\*를 사용하여 데이터를 논리적으로 완벽하게 분리합니다.

- **장점:** 서비스마다 별도의 DB 인스턴스를 운영하는 것에 비해, 초기 설정과 관리가 용이하여 개발 속도와 비용 효율성을 높일 수 있습니다. 프로젝트가 성장하여 특정 서비스의 DB 부하가 커지면, 해당 서비스의 DB만 별도 인스턴스로 분리하는 유연한 확장이 가능합니다.

#### **2.4. 동시성 제어: 비관적 잠금 (Pessimistic Locking)**

'보상 모두 받기' API와 같이 동시에 같은 요청이 여러 번 경우 발생할 수 있는 Race Condition을 방지하기 위해 \*\*데이터베이스의 비관적 잠금(`SELECT FOR UPDATE`)\*\*을 사용합니다.

- **동작 방식:** `reward-service` 내부에 사용자별 잠금을 위한 `reward_user_locks` 테이블을 두고, 보상 처리 트랜잭션을 시작할 때 해당 사용자의 행을 잠급니다. 이를 통해 특정 사용자에 대한 보상 지급 로직은 한 번에 하나씩만 순차적으로 실행되도록 보장하여, 활동 중복 사용이나 보상 횟수 초과와 같은 데이터 정합성 문제를 원천적으로 방지합니다.

#### **2.5. Observability: 분산 추적과 구조화된 로깅**

- **상관관계 ID (Correlation ID):** FastAPI 미들웨어를 사용하여 모든 요청에 `X-Request-ID` 헤더를 부여합니다. 이 ID는 이벤트 메시지를 통해 다른 서비스로 전파되며, 모든 로그에 기록됩니다. 이를 통해 분산된 서비스 환경에서도 특정 요청의 전체 흐름을 쉽게 추적할 수 있습니다.
- **구조화된 로깅 (JSON):** 모든 로그를 JSON 형식으로 출력하도록 설정하여, Datadog, ELK 스택과 같은 로그 수집 및 분석 시스템에서 파싱하고 검색하기 용이하도록 설계했습니다.

### **3. 로컬 개발 환경 설정**

#### **3.1. 사전 요구사항**

- Docker
- Docker Compose
- Python 3.11+

#### **3.2. 초기 설정**

1.  **Repository 복제:**
    ```bash
    git clone <repository_url>
    cd animal
    ```
2.  **.env 파일 생성:**
    `.env.example` 파일을 복사하여 `.env` 파일을 생성하고, 내부 변수들을 로컬 환경에 맞게 설정합니다.
    ```bash
    cp .env.example .env
    ```
3.  **JWT 비밀키 생성:**
    `secrets` 디렉토리 내에 JWT 서명에 사용할 `jwt_private.pem`과 `jwt_public.pem` 키 쌍을 생성합니다. example이 있습니다.
    ```bash
    cp ./secrets/jwt_private.pem.example ./secrets/jwt_private.pem
    cp ./secrets/jwt_public.pem.example ./secrets/jwt_public.pem
    ```

---

### **4. 서비스 실행 방법**

#### **4.1. 개발 환경 실행**

소스 코드 변경 시 자동으로 서버가 재시작되는 \*\*핫 리로딩(Hot-reloading)\*\*이 활성화된 모드로 실행됩니다.

```bash
docker compose up
```

- `docker-compose.override.yml`은 소스 코드를 컨테이너에 볼륨 마운트하고, `--reload` 옵션을 활성화하는 개발 전용 설정입니다.

#### **4.2. 프로덕션 환경 실행**

실제 운영 환경과 동일한 방식으로 실행됩니다.

```bash
docker compose -f docker-compose.yml up -d --build
```

#### **4.3. 서비스 중지**

```bash
docker compose down
```

---

### **5. 주요 개발 워크플로우**

#### **5.1. 데이터베이스 마이그레이션 (Alembic)**

모델(SQLAlchemy model)을 수정하거나 추가한 후, 데이터베이스 스키마에 변경사항을 반영합니다.

1.  **리비전 파일 생성:**
    ```bash
    # 예: activity-service에 "add_new_column" 리비전 생성
    docker compose run --rm activity-service alembic revision --autogenerate -m "add_new_column"
    ```
2.  **마이그레이션 적용:**
    ```bash
    # 예: activity-service의 모든 최신 마이그레이션을 DB에 적용
    docker compose run --rm activity-service alembic upgrade head
    ```

#### **5.2. 코드 스타일 검사 및 포맷팅**

일관된 코드 스타일을 위해 `black`과 `ruff`를 사용합니다.

```bash
# 코드 포맷팅
black .

# 린트 검사 및 자동 수정
ruff check . --fix
```

---

### **6. 데이터베이스 스키마**

본 프로젝트는 서비스별로 스키마를 분리하는 Schema-per-service 전략을 사용합니다. 전체 스키마 구조는 아래 ERD를 통해 확인하실 수 있으며, 상세한 컬럼 정보 및 변경 이력은 각 서비스의 `app/models` 와 `alembic/versions` 디렉토리에 있습니다.

![ERD](./erd.png)

| 스키마 | 테이블명 | 주요 역할 |
| :--- | :--- | :--- |
| `auth` | `users` | 사용자 계정 정보 저장 |
| | `sessions` | Refresh Token 세션 관리 |
| `activity` | `activities` | 사용자 활동 생성 기록 |
| `reward` | `activity_logs` | 보상 서비스에서 구독한 활동 로그 |
| | `user_rewards` | 사용자에게 지급된 보상 내역 |
| | `user_activity_rewards` | 어떤 활동으로 어떤 보상이 지급되었는지 연결 |
| | `reward_user_locks` | 보상 지급 시 동시성 제어를 위한 잠금 테이블 |

### **7. API 엔드포인트 명세**

API 게이트웨이 주소는 `http://localhost:8080` 입니다.

#### **1. 회원가입**

- **Method:** `POST`
- **URL:** `/auth/sign-up`
- **Body:**
  ```json
  {
    "email": "test@example.com",
    "password": "password123"
  }
  ```

#### **2. 로그인**

- **Method:** `POST`
- **URL:** `/auth/login`
- **Body:**
  ```json
  {
    "email": "test@example.com",
    "password": "password123"
  }
  ```
- **Response:** JWT `access_token`과 `refresh_token`이 반환됩니다.
- `refresh_token`용 Endpoint는 `/auth/refresh`에 있습니다.

#### **3. 활동 추가**

- **Method:** `POST`
- **URL:** `/activities`
- **Authorization:** `Bearer <access_token>`
- **Body:**
  ```json
  {
    "type": "animal_adoption",
    "description": "Adopted a cat named Nabi"
  }
  ```
  - `type` 종류: `"animal_adoption"`, `"animal_shelter_volunteer"`

#### **4. 보상 자격 현황 조회**

- **Method:** `GET`
- **URL:** `/rewards/status`
- **Authorization:** `Bearer <access_token>`

#### **5. 보상 모두 받기**

- **Method:** `POST`
- **URL:** `/rewards/claim-all`
- **Authorization:** `Bearer <access_token>`

