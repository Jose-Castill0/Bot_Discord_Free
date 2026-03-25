import json
import logging
import os
import random
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

from game_news import (
    COMPETITIVE_GAMES,
    RPG_GAMES,
    get_all_gaming_news,
    get_competitive_game_news,
    get_rpg_game_news,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DISCORD_API_BASE = "https://discord.com/api/v10"
MAX_NEWS_ITEMS = 5
DEFAULT_STATE_DIR = Path(__file__).with_name("data")
ROTATION_ORDER = ["general", "competitive", "rpg"]


def get_state_dir():
    return Path(os.getenv("FREE_BOT_DATA_DIR", str(DEFAULT_STATE_DIR)))


def get_state_file():
    return get_state_dir() / "free_state.json"


def ensure_state_dir():
    get_state_dir().mkdir(parents=True, exist_ok=True)


def load_state():
    ensure_state_dir()
    state_file = get_state_file()
    if not state_file.exists():
        return {"sent_links": [], "last_mode": None}

    try:
        with state_file.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("No pude leer el archivo de estado %s: %s", state_file, exc)
        return {"sent_links": [], "last_mode": None}

    if not isinstance(data, dict):
        return {"sent_links": [], "last_mode": None}

    data.setdefault("sent_links", [])
    data.setdefault("last_mode", None)
    return data


def save_state(state):
    ensure_state_dir()
    state_file = get_state_file()
    temp_file = state_file.with_suffix(".tmp")
    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    temp_file.replace(state_file)


def normalize_mode(raw_mode, state):
    mode = (raw_mode or "rotate").strip().lower()
    if mode in {"general", "competitive", "rpg"}:
        return mode

    last_mode = state.get("last_mode")
    if last_mode not in ROTATION_ORDER:
        return ROTATION_ORDER[0]

    next_index = (ROTATION_ORDER.index(last_mode) + 1) % len(ROTATION_ORDER)
    return ROTATION_ORDER[next_index]


def unique_key(news_item):
    return news_item.get("link") or news_item.get("title") or ""


def deduplicate_news(news_items):
    results = []
    seen = set()
    for news_item in news_items:
        key = unique_key(news_item)
        if not key or key in seen:
            continue
        seen.add(key)
        results.append(news_item)
    return results


def fetch_news(mode):
    if mode == "general":
        return (
            get_all_gaming_news(limit_per_source=2),
            "Noticias de videojuegos",
            "Edicion Free: resumen general de Xbox, Steam y Epic Games.",
            0x3498DB,
        )

    if mode == "competitive":
        selected_games = random.sample(COMPETITIVE_GAMES, k=min(2, len(COMPETITIVE_GAMES)))
        news_items = []
        for game in selected_games:
            news_items.extend(get_competitive_game_news(game_name=game, limit=2))
        return (
            deduplicate_news(news_items),
            "Noticias de juegos competitivos",
            "Edicion Free: actualizaciones de " + ", ".join(selected_games) + ".",
            0xE74C3C,
        )

    selected_games = random.sample(RPG_GAMES, k=min(2, len(RPG_GAMES)))
    news_items = []
    for game in selected_games:
        news_items.extend(get_rpg_game_news(game_name=game, limit=2))
    return (
        deduplicate_news(news_items),
        "Noticias de juegos RPG",
        "Edicion Free: novedades de " + ", ".join(selected_games) + ".",
        0x9B59B6,
    )


def pick_news_to_send(news_items, sent_links):
    fresh_items = []
    fallback_items = []
    batch_keys = set()

    for news_item in news_items:
        key = unique_key(news_item)
        if not key or key in batch_keys:
            continue

        batch_keys.add(key)
        fallback_items.append(news_item)

        if key not in sent_links and len(fresh_items) < MAX_NEWS_ITEMS:
            fresh_items.append(news_item)

    if fresh_items:
        return fresh_items

    return fallback_items[:MAX_NEWS_ITEMS]


def truncate(text, limit):
    value = str(text or "").strip()
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def build_embed(news_items, mode, title, description, color):
    embed = {
        "title": truncate(title, 256),
        "description": truncate(description, 4096),
        "color": color,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "fields": [],
        "footer": {
            "text": f"Bot Discord Free | Modo: {mode}"
        },
    }

    for index, news_item in enumerate(news_items[:MAX_NEWS_ITEMS], start=1):
        details = []
        if news_item.get("game"):
            details.append(f"Juego: {news_item['game']}")
        details.append(f"Fuente: {news_item.get('source', 'Desconocida')}")
        if news_item.get("date"):
            details.append(f"Fecha: {news_item['date']}")
        if news_item.get("link"):
            details.append(f"[Leer mas]({news_item['link']})")

        embed["fields"].append(
            {
                "name": truncate(f"{index}. {news_item.get('title', 'Sin titulo')}", 256),
                "value": truncate("\n".join(details) or "Sin detalles.", 1024),
                "inline": False,
            }
        )

    for news_item in news_items:
        if news_item.get("image"):
            embed["thumbnail"] = {"url": news_item["image"]}
            break

    return embed


def post_with_webhook(webhook_url, embed):
    payload = {"embeds": [embed]}
    username = os.getenv("FREE_BOT_WEBHOOK_NAME", "Bot Discord Free")
    if username:
        payload["username"] = username

    response = requests.post(webhook_url, json=payload, timeout=20)
    response.raise_for_status()


def post_with_bot_token(token, channel_id, embed):
    url = f"{DISCORD_API_BASE}/channels/{channel_id}/messages"
    headers = {
        "Authorization": f"Bot {token}",
        "Content-Type": "application/json",
    }
    response = requests.post(url, headers=headers, json={"embeds": [embed]}, timeout=20)
    response.raise_for_status()


def publish_embed(embed):
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")
    token = os.getenv("DISCORD_TOKEN")
    channel_id = os.getenv("DISCORD_CHANNEL_ID")

    if webhook_url:
        post_with_webhook(webhook_url, embed)
        logger.info("Noticias publicadas mediante webhook.")
        return "webhook"

    if token and channel_id:
        post_with_bot_token(token, channel_id, embed)
        logger.info("Noticias publicadas usando el bot por API REST.")
        return "bot-rest"

    raise ValueError(
        "Configura DISCORD_WEBHOOK_URL o bien DISCORD_TOKEN y DISCORD_CHANNEL_ID."
    )


def update_state(state, mode, news_items, transport):
    history = []
    seen = set()

    for news_item in news_items:
        key = unique_key(news_item)
        if key and key not in seen:
            history.append(key)
            seen.add(key)

    for old_key in state.get("sent_links", []):
        if old_key and old_key not in seen:
            history.append(old_key)
            seen.add(old_key)

    state["sent_links"] = history[:200]
    state["last_mode"] = mode
    state["last_transport"] = transport
    state["last_run_utc"] = datetime.now(timezone.utc).isoformat()
    save_state(state)


def main():
    load_dotenv()

    state = load_state()
    mode = normalize_mode(os.getenv("NEWS_MODE", "rotate"), state)
    logger.info("Modo seleccionado para esta ejecucion: %s", mode)

    news_items, title, description, color = fetch_news(mode)
    selected_items = pick_news_to_send(news_items, set(state.get("sent_links", [])))

    if not selected_items:
        logger.warning("No se encontraron noticias para publicar.")
        return

    embed = build_embed(selected_items, mode, title, description, color)

    dry_run = os.getenv("DRY_RUN", "0").strip().lower() in {"1", "true", "yes"}
    if dry_run:
        print(json.dumps(embed, ensure_ascii=False, indent=2))
        logger.info("DRY_RUN activo: no se publico nada en Discord.")
        return

    transport = publish_embed(embed)
    update_state(state, mode, selected_items, transport)
    logger.info("Ejecucion completada correctamente.")


if __name__ == "__main__":
    main()
