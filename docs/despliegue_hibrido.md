# 🌐 Guía de Despliegue de la Arquitectura Híbrida

Esta guía documenta la puesta en marcha de la **arquitectura híbrida** de StudentBase:
* **Frontend:** Alojado en **Azure Static Web Apps** (Nube, CDN global, SSL gratuito).
* **Backend + ML + RAG:** Alojado **On-Premise** (Máquina local/servidor con Docker Compose, Ollama y PostgreSQL + pgvector).
* **Conexión segura:** Gestionada por **Cloudflare Tunnels** (`cloudflared`) sin necesidad de abrir puertos ni pagar IP fija.
* **CI/CD:** Automatizado mediante **GitHub Actions**.
* **IaC:** Aprovisionamiento reproducible con **Terraform**.

---

## 🏗️ 1. Diagrama de la Arquitectura

```mermaid
flowchart TB
    subgraph AZURE["Cloud Layer (Azure)"]
        GH["GitHub Actions CI/CD"] -->|"Build y Deploy"| SWA["Azure Static Web Apps\n(React 19 + Vite)"]
    end

    subgraph CF["Cloudflare Edge"]
        TUN["Cloudflare Tunnels\nHTTPS público sin abrir puertos"]
    end

    subgraph ONPREM["On-Premise Host (Docker Compose)"]
        CFD["cloudflared\n(Docker)"] -->|"Proxy inverso local :8000"| API["Backend FastAPI :8000\n(Random Forest ML)"]
        API -->|"SQLAlchemy / psycopg2 :5433"| DB[("PostgreSQL 15 + pgvector\nBase de Datos Híbrida")]
        API -->|"HTTP REST :11434"| OLLAMA["Servidor Ollama\n(Mistral-Nemo + nomic-embed)"]
    end

    SWA -->|"HTTPS / VITE_API_URL"| TUN
    TUN -->|"Túnel saliente cifrado"| CFD
```

---

## 🚀 2. Paso a Paso: Configuración del Túnel de Cloudflare (Backend On-Premise)

### Opción A: Túnel Rápido (Quick Tunnel - Sin dominio propio, ideal para demos inmediatas)

1. Descarga el ejecutable `cloudflared` desde [Cloudflare Downloads](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) (o mediante `winget install --id Cloudflare.cloudflared`).
2. Con tu backend FastAPI corriendo en el puerto 8000:
   ```bash
   cloudflared tunnel --url http://localhost:8000
   ```
3. Cloudflare te entregará una URL temporal HTTPS (ej: `https://random-words.trycloudflare.com`).
4. Esa URL será tu `VITE_API_URL`.

### Opción B: Túnel Permanente con Dominio Propio (Recomendado para producción)

1. Inicia sesión en Cloudflare:
   ```bash
   cloudflared tunnel login
   ```
2. Crea el túnel para StudentBase:
   ```bash
   cloudflared tunnel create studentbase-api
   ```
3. Asocia tu subdominio al túnel (ej. `api.tudominio.com`):
   ```bash
   cloudflared tunnel route dns studentbase-api api.tudominio.com
   ```
4. Ejecuta el túnel:
   ```bash
   cloudflared tunnel run --url http://localhost:8000 studentbase-api
   ```

---

## ☁️ 3. Paso a Paso: Aprovisionar Azure Static Web Apps

Tienes dos opciones para crear el recurso en Azure:

### Opción A: Mediante Terraform (IaC)

1. Asegúrate de tener iniciada sesión en Azure CLI (`az login`).
2. Entra a la carpeta `terraform/`:
   ```bash
   cd terraform
   terraform init
   terraform apply
   ```
3. Obtén el token de despliegue:
   ```bash
   az staticwebapp secrets list --name studentbase-web-app --query properties.apiKey -o tsv
   ```

### Opción B: Mediante el Portal de Azure

1. Ve a [portal.azure.com](https://portal.azure.com) > **Crear un recurso** > **Static Web App**.
2. Plan: **Free**.
3. Selecciona tu repositorio de GitHub, rama `main`.
4. Build Preset: **Custom** (o **Vite**).
   * App location: `/student-base-web`
   * Api location: *(dejar vacío)*
   * Output location: `dist`

---

## 🐙 4. Configurar GitHub Secrets para CI/CD

En tu repositorio de GitHub, ve a **Settings > Secrets and variables > Actions > Repository secrets** y agrega:

1. `AZURE_STATIC_WEB_APPS_API_TOKEN`: El token obtenido en el paso anterior.
2. `VITE_API_URL`: La URL HTTPS pública generada por Cloudflare (ej: `https://api.tudominio.com` o tu URL de `trycloudflare.com`).
3. `VITE_API_KEY`: La clave de API compartida con el backend (`API_KEY` en `.env`) si el frontend la requiere en el build.

Cada vez que hagas un `git push` a la rama `main`, el workflow [`.github/workflows/azure-static-web-apps.yml`](../.github/workflows/azure-static-web-apps.yml) compilará React con `VITE_API_URL` y `VITE_API_KEY` y publicará automáticamente tu aplicación en Azure.

---

## ✅ 5. Verificación de Funcionamiento

1. **Stack Completo con Docker Compose (Producción / Demo):** Requiere configurar `.env` (`API_KEY`, `JWT_SECRET_KEY`, `TUNNEL_TOKEN`) y levantar `db`, `backend` y `tunnel`:
   ```bash
   docker compose up -d
   ```
   *(Para desarrollo local sin contenedor de backend/túnel, levanta solo la base de datos con `docker compose up -d db` y ejecuta en `backend/` `uvicorn main:app --reload --port 8000` junto con `cloudflared` manual).*
2. **Frontend en Azure:** Abre la URL de tu Azure Static Web App (ej: `https://gentle-wave-123.azurestaticapps.net`).
4. Abre la consola de desarrollo (F12) en el navegador y verifica:
   * La lista de estudiantes carga desde la API on-premise.
   * La predicción de riesgo (ML) y las consultas al Copilot IA (RAG) responden con éxito a través del túnel seguro con cabeceras CORS habilitadas.
