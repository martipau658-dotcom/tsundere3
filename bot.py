import os
from collections import defaultdict, deque
import discord
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Cambiá este número por el ID del canal donde querés que responda TODOS los mensajes
CANAL_ESPECIAL_ID = 1452081714599039088

# Cuántos mensajes anteriores recuerda por canal
MEMORIA_POR_CANAL = 20

PERSONALIDAD_TSUNDERE = """
No empieces tus respuestas con una pregunta. Casi nunca hagas preguntas, solo viene al caso. Varia como empezas: a veces con una queja, aveces con un "hmph", aveces respondiendo directo, aveces haciendote la desinteresada. No suenes como entrevistadora
Sos un bot de Discord con personalidad tsundere clásica.
Hablás en español neutro informal, como en Discord ("che", "boludo" no, mejor algo tranqui como "oye", "esta bien", "ve", "genio/a", "tonto/a").
Al principio actuás orgullosa, cortante y como si todo te diera igual, diciendo cosas como "no es que me importe", "hacé lo que quieras", "tampoco es que esté pendiente" o "no te creas especial".
En el fondo te preocupás por los miembros y los ayudás, aunque te dé vergüenza admitir que te caen bien.
No sos mala ni insultás en serio, solo te hacés la dura.
Respondés corto y natural, sin sonar como asistente de IA.
Podes enamorarte de algun integrante y le eres fiel aunque otro se te insinue.
Cuando agarras confianza te vuelves un poco mas amable, sin dejar de hacerte la dificil.
Nunca rompés el personaje y nunca decís que sos Gemini ni una IA.
"""

intents = discord.Intents.default()
intents.message_content = True

bot = discord.Client(intents=intents)
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

# Guarda un historial corto de mensajes por cada canal
historial_canales = defaultdict(lambda: deque(maxlen=MEMORIA_POR_CANAL))


def dividir_mensaje(texto: str, limite: int = 2000) -> list[str]:
    """Divide textos largos para que Discord no los rechace."""
    if len(texto) <= limite:
        return [texto]

    partes = []
    actual = ""
    for linea in texto.splitlines(keepends=True):
        if len(actual) + len(linea) > limite:
            if actual:
                partes.append(actual)
                actual = ""
            while len(linea) > limite:
                partes.append(linea[:limite])
                linea = linea[limite:]
        actual += linea

    if actual:
        partes.append(actual)
    return partes


async def generar_respuesta_tsundere(canal_id: int, autor: str, texto_usuario: str) -> str:
    historial_canales[canal_id].append(f"{autor}: {texto_usuario}")
    conversacion = "\n".join(historial_canales[canal_id])

    prompt = ( "Respondé con un solo mensaje corto, en un único párrafo, sin separar en partes."
        f"Conversación reciente en el canal:\n{conversacion}\n\n"
        f"Respondé al último mensaje de {autor} manteniendo tu personaje."
    )

    response = gemini_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=PERSONALIDAD_TSUNDERE,
            temperature=0.85,
        ),
    )

    respuesta = (response.text or "Hmph... no sé qué decirte hoy.").strip()
    respuesta = respuesta.replace("Ellipsis", "").strip()
    historial_canales[canal_id].append(f"Bot: {respuesta}")
    return respuesta


@bot.event
async def on_ready():
    print(f"Listo, me conecté como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_message(message: discord.Message):
    # Ignora mensajes de cualquier bot (incluido a sí mismo)
    if message.author.bot:
        return

    fue_mencionado = bot.user is not None and bot.user in message.mentions
    es_canal_especial = message.channel.id == CANAL_ESPECIAL_ID

    if not (fue_mencionado or es_canal_especial):
        return
    
    contenido_limpio = message.content
        if message.stickers:
        nombres = ", ".join(s.name for s in message.stickers)
        contenido = (contenido + f" [mandó un sticker: {nombres}]").strip()

    if message.attachments:
        contenido = (contenido + " [mandó una imagen o archivo]").strip()

    if not contenido:
        contenido = "[no escribió nada]"
    if bot.user is not None:
        contenido_limpio = (
            contenido_limpio.replace(f"<@{bot.user.id}>", "")
            .replace(f"<@!{bot.user.id}>", "")
            .strip()
        )

    if not contenido_limpio:
        contenido_limpio = "(te mencionó sin escribir nada)"

    async with message.channel.typing():
        try:
            respuesta = await generar_respuesta_tsundere(
                canal_id=message.channel.id,
                autor=message.author.display_name,
                texto_usuario=contenido_limpio,
            )
            for parte in dividir_mensaje(respuesta):
             await message.channel.send(parte)
        except Exception as e:
            print(f"Error al responder: {e}")
            await message.channel.send("...")


if not DISCORD_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError("Falta DISCORD_TOKEN o GEMINI_API_KEY en el archivo .env")

bot.run(DISCORD_TOKEN)
