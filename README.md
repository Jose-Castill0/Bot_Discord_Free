# Bot Discord Free

Esta edicion esta pensada para funcionar gratis o casi gratis usando ejecuciones por demanda o programadas.

## Idea de la version free

En vez de mantener un bot conectado 24/7 a Discord, esta version:

- corre una vez
- busca noticias
- publica el resumen
- guarda estado local
- termina

Eso la hace mucho mas compatible con opciones gratuitas como jobs programados, GitHub Actions o ejecuciones manuales.

## Como publica en Discord

Tienes dos formas:

1. `DISCORD_TOKEN` + `DISCORD_CHANNEL_ID`
   Esto publica usando la API REST de Discord y mantiene la identidad de tu bot.

2. `DISCORD_WEBHOOK_URL`
   Esto publica usando un webhook del canal.

Si configuras ambas, se prioriza `DISCORD_WEBHOOK_URL`.

## Diferencia con la version premium

- **Premium**: bot conectado, comandos en tiempo real, autopost continuo.
- **Free**: publicador por ejecucion, sin conexion permanente, ideal para planes gratuitos.

## Archivos principales

- `main.py`: ejecuta una publicacion y termina.
- `game_news.py`: scraping de noticias.
- `data/free_state.json`: historial local para evitar repetir enlaces.
- `.github/workflows/news-free.yml`: ejemplo listo para GitHub Actions.

## Variables de entorno

- `DISCORD_TOKEN`
- `DISCORD_CHANNEL_ID`
- `DISCORD_WEBHOOK_URL`
- `NEWS_MODE=rotate`
- `FREE_BOT_DATA_DIR=./data`
- `DRY_RUN=0`
- `FREE_BOT_WEBHOOK_NAME=Bot Discord Free`

## Modos disponibles

- `rotate`
- `general`
- `competitive`
- `rpg`

## Uso local

1. Instala dependencias con `pip install -r requirements.txt`.
2. Copia `.env.example` a `.env`.
3. Completa tus variables.
4. Ejecuta `python main.py`.

## Como usarlo gratis

La opcion mas creativa para esta edicion es no tratarlo como un bot always-on.

Usalo como publicador programado:

- GitHub Actions con cron
- Replit con ejecucion manual o programada si tu plan lo permite
- Task Scheduler de Windows
- cualquier runner que ejecute `python main.py`

## GitHub Actions

Ya deje un workflow base en `.github/workflows/news-free.yml`.

Solo necesitas subir este proyecto a GitHub y agregar estos secrets:

- `DISCORD_TOKEN`
- `DISCORD_CHANNEL_ID`
- o `DISCORD_WEBHOOK_URL`

Por defecto el workflow corre cada 3 horas y tambien se puede lanzar manualmente.

## Nota importante

Si quieres que publique con el mismo nombre e identidad de tu bot premium, usa:

- `DISCORD_TOKEN`
- `DISCORD_CHANNEL_ID`

Eso usa el bot por API REST, pero sin abrir una conexion persistente al gateway.
