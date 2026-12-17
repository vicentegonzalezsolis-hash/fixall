# Fixall — Sistema de gestión para talleres mecánicos

PWA mobile-first para talleres de reparación en Chile.

## Stack
- **Next.js 14** (App Router)
- **Supabase** (Auth + PostgreSQL + Storage + Realtime)
- **Tailwind CSS** con diseño dark custom
- **TypeScript** estricto
- **WhatsApp** vía links `wa.me` (sin API, el mecánico aprieta Enviar)

## Setup rápido

### 1. Instalar dependencias
```bash
npm install
```

### 2. Variables de entorno
```bash
cp .env.local.example .env.local
# Completa con tus credenciales
```

### 3. Base de datos Supabase
En el SQL Editor de Supabase ejecuta los archivos en orden:
```
supabase/migrations/001_initial_schema.sql
supabase/migrations/002_fotos_por_etapa.sql
supabase/migrations/003_cerrar_lectura_publica.sql
```

### 4. Configurar Supabase Auth
En Authentication → URL Configuration:
- Site URL: `http://localhost:3000`
- Redirect URLs: `http://localhost:3000/auth/callback`

### 5. Correr en desarrollo
```bash
npm run dev
```

## Estructura

```
app/
  login/           → Magic link auth
  dashboard/       → OTs activas + stats
  ot/
    nueva/         → Crear OT con autocompletado de patente
    [id]/          → Detalle OT: items, fotos, estado, presupuesto
  patentes/        → Lista de vehículos
  patentes/nueva/  → Registrar vehículo
  patentes/[pat]/  → Historial del vehículo
  inventario/      → Stock con alertas
  reportes/        → Métricas mensuales
  perfil/          → Config del taller
  p/[token]/       → Presupuesto público para el cliente (sin auth)
  api/
    presupuesto/[token]/ → El cliente aprueba o rechaza (servidor, por token)

components/
  OTCard.tsx       → Card de OT en lista
  EstadoBadge.tsx  → Badge de estado con colores
  FotoGrid.tsx     → Grid de fotos con lightbox
  FotoUploader.tsx → Upload a Supabase Storage
  BottomNav.tsx    → Navegación mobile

lib/
  supabase/        → Clientes (browser, server, middleware)
  whatsapp.ts      → Links wa.me y textos de los mensajes

types/
  database.ts      → Tipos TypeScript de todas las tablas
```

## Flujo principal
1. Taller crea OT → autocompletado de patente → formulario vehículo/cliente
2. Agrega trabajos y repuestos → totales con IVA calculados automáticamente
3. Sube fotos de diagnóstico
4. Botón "Enviar presupuesto por WhatsApp" abre WhatsApp con el link `/p/[token]`
5. Cliente ve presupuesto público: fotos, desglose, total → aprueba/rechaza (se guarda en la OT)
6. Taller ve "Aprobado" o "Rechazado" en la OT
7. Con la OT en "Listo" → botón para avisar el retiro por WhatsApp
8. Cierra OT y documenta con fotos de salida

## Seguridad
- Nunca subas `.env.local` (está en `.gitignore`).
- La página pública `/p/[token]` y la aprobación leen y escriben en el servidor con service role, filtrando por token. Las tablas no tienen lectura pública.
