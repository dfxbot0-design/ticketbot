import sys
import types
sys.modules['audioop'] = types.ModuleType('audioop')
import discord
from discord.ext import commands
import json
import os

# ------ configler---------
with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

intents = discord.Intents.default()
intents.messages = True
intents.message_content = True
intents.guilds = True
intents.reactions = True
intents.members = True

bot = commands.Bot(command_prefix="t!", intents=intents)


#----cog yükleme-----
@bot.event
async def on_ready():
    print(f"🟢 {bot.user} olarak giriş yapildi.")
    for filename in os.listdir("./cogs"):
        if filename.endswith(".py"):
            await bot.load_extension(f"cogs.{filename[:-3]}")
    print("🔧 Tüm cogslar yüklendi.")

bot.run(config["token"])          
