"""
Modulo para obtener noticias y actualizaciones de videojuegos de varias fuentes.
"""
from datetime import datetime
from html import unescape
import logging
from urllib.parse import quote_plus, urljoin
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GameNewsTracker:
    """Clase para rastrear y obtener noticias de videojuegos de diferentes fuentes."""

    def __init__(self):
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        }

    def _fetch_html(self, url):
        """Descarga HTML con configuracion consistente para todas las fuentes."""
        response = requests.get(url, headers=self.headers, timeout=10)
        response.raise_for_status()
        response.encoding = response.apparent_encoding or response.encoding
        return response.text

    def _fetch_xml(self, url):
        """Descarga y parsea feeds XML/RSS de forma consistente."""
        response = requests.get(url, headers=self.headers, timeout=10)
        response.raise_for_status()
        return ET.fromstring(response.content)

    def _iter_feed_items(self, root):
        """Itera elementos item sin depender del namespace del feed."""
        return [element for element in root.iter() if element.tag.split("}")[-1] == "item"]

    def _get_feed_text(self, item, *tag_names):
        """Obtiene texto del primer hijo cuyo nombre local coincide."""
        wanted = set(tag_names)

        for child in item:
            local_name = child.tag.split("}")[-1]
            if local_name in wanted:
                text = "".join(child.itertext()).strip()
                if text:
                    return unescape(text)

        return ""

    def _extract_image_from_html(self, raw_html, base_url):
        """Extrae una imagen desde el HTML de una descripcion RSS si existe."""
        if not raw_html:
            return None

        soup = BeautifulSoup(raw_html, "html.parser")
        image = soup.find("img")
        if image and image.get("src"):
            return urljoin(base_url, image.get("src"))

        return None

    def _parse_feed_news(self, feed_url, source, limit=5):
        """Convierte un feed RSS/XML en una lista uniforme de noticias."""
        root = self._fetch_xml(feed_url)
        news_items = []

        for item in self._iter_feed_items(root)[:limit]:
            title = self._get_feed_text(item, "title")
            link = self._get_feed_text(item, "link")
            date = self._get_feed_text(item, "pubDate", "date", "updated")
            description_html = self._get_feed_text(item, "description", "encoded")

            if not title or not link:
                continue

            news_items.append(
                {
                    "title": title,
                    "link": urljoin(feed_url, link),
                    "date": date or "Fecha no disponible",
                    "image": self._extract_image_from_html(description_html, feed_url),
                    "source": source,
                }
            )

        return news_items

    def get_xbox_news(self, limit=5):
        """Obtiene noticias del blog de Xbox."""
        try:
            return self._parse_feed_news(
                "https://news.xbox.com/es-latam/feed/",
                "Xbox",
                limit=limit,
            )
        except Exception as exc:
            logger.error("Error al obtener noticias de Xbox: %s", exc)
            return []

    def get_steam_news(self, limit=5):
        """Obtiene noticias desde Steam."""
        try:
            return self._parse_feed_news(
                "https://store.steampowered.com/feeds/news.xml?cc=us&l=english",
                "Steam",
                limit=limit,
            )
        except Exception as exc:
            logger.error("Error al obtener noticias de Steam: %s", exc)
            return []

    def get_epic_games_news(self, limit=5):
        """Obtiene noticias desde Epic Games Store."""
        try:
            logger.warning(
                "Epic Games Store esta bloqueando el acceso automatizado en este entorno; se omitira esta fuente por ahora."
            )
            return []
        except Exception as exc:
            logger.error("Error al obtener noticias de Epic Games: %s", exc)
            return []

    def get_game_specific_news(self, game, limit=3):
        """Obtiene noticias especificas para un juego concreto."""
        try:
            search_term = quote_plus(f"{game} update patch notes official")
            url = f"https://www.google.com/search?q={search_term}&tbm=nws"
            soup = BeautifulSoup(self._fetch_html(url), "html.parser")
            news_items = []

            for result in soup.select(".SoaBEf")[:limit]:
                try:
                    title_elem = result.select_one(".mCBkyc")
                    link_elem = result.select_one("a")
                    source_elem = result.select_one(".CEMjEf")
                    date_elem = result.select_one(".OSrXXb")

                    if not title_elem or not link_elem:
                        continue

                    link = link_elem.get("href", "")
                    if "/url?q=" in link:
                        link = link.split("/url?q=", 1)[1].split("&", 1)[0]

                    if not link.startswith("http"):
                        continue

                    news_items.append(
                        {
                            "title": title_elem.get_text(strip=True),
                            "link": link,
                            "date": (
                                date_elem.get_text(strip=True)
                                if date_elem
                                else "Fecha reciente"
                            ),
                            "source": (
                                source_elem.get_text(strip=True)
                                if source_elem
                                else "Fuente desconocida"
                            ),
                            "game": game,
                        }
                    )
                except Exception as exc:
                    logger.error(
                        "Error al procesar una noticia especifica de %s: %s",
                        game,
                        exc,
                    )

            return news_items
        except Exception as exc:
            logger.error("Error al obtener noticias especificas de %s: %s", game, exc)
            return []

    def format_news_embed(self, news_item):
        """Formatea una noticia en estructura compatible con discord.Embed."""
        embed_data = {
            "title": news_item.get("title", "Sin titulo"),
            "description": news_item.get(
                "description",
                "Haz clic en el titulo para mas informacion.",
            ),
            "url": news_item.get("link", ""),
            "color": 0x3498DB,
            "fields": [],
        }

        if "date" in news_item:
            embed_data["fields"].append(
                {"name": "Fecha", "value": news_item["date"], "inline": True}
            )

        if "source" in news_item:
            embed_data["fields"].append(
                {"name": "Fuente", "value": news_item["source"], "inline": True}
            )

        if "game" in news_item:
            embed_data["fields"].append(
                {"name": "Juego", "value": news_item["game"], "inline": True}
            )

        if news_item.get("image"):
            embed_data["image"] = {"url": news_item["image"]}

        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        embed_data["footer"] = {"text": f"Consultado el {now}"}
        return embed_data


COMPETITIVE_GAMES = [
    "Call of Duty Warzone",
    "League of Legends",
    "Apex Legends",
    "Fortnite",
    "Valorant",
    "Counter Strike 2",
]

RPG_GAMES = [
    "The Elder Scrolls",
    "Dark Souls",
    "Elden Ring",
    "Baldur's Gate",
    "Diablo IV",
    "Dragon Age",
]


def _deduplicate_news(news_items):
    """Elimina noticias repetidas por enlace o titulo."""
    unique_news = []
    seen_keys = set()

    for news_item in news_items:
        key = news_item.get("link") or news_item.get("title")
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        unique_news.append(news_item)

    return unique_news


def get_all_gaming_news(limit_per_source=3):
    """Obtiene noticias combinadas de todas las fuentes."""
    tracker = GameNewsTracker()
    all_news = []
    all_news.extend(tracker.get_xbox_news(limit=limit_per_source))
    all_news.extend(tracker.get_steam_news(limit=limit_per_source))
    all_news.extend(tracker.get_epic_games_news(limit=limit_per_source))
    return _deduplicate_news(all_news)


def get_competitive_game_news(game_name=None, limit=3):
    """Obtiene noticias de juegos competitivos."""
    tracker = GameNewsTracker()
    news_items = []

    if game_name:
        news_items.extend(tracker.get_game_specific_news(game_name, limit=limit))
    else:
        for game in COMPETITIVE_GAMES[:2]:
            news_items.extend(tracker.get_game_specific_news(game, limit=limit))

    return _deduplicate_news(news_items)


def get_rpg_game_news(game_name=None, limit=3):
    """Obtiene noticias de juegos RPG."""
    tracker = GameNewsTracker()
    news_items = []

    if game_name:
        news_items.extend(tracker.get_game_specific_news(game_name, limit=limit))
    else:
        for game in RPG_GAMES[:2]:
            news_items.extend(tracker.get_game_specific_news(game, limit=limit))

    return _deduplicate_news(news_items)


def format_news_for_discord(news_list):
    """Formatea una lista de noticias para mostrarlas como embeds."""
    tracker = GameNewsTracker()
    return [tracker.format_news_embed(news_item) for news_item in news_list]
