import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
import sys

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load environment variables from .env file
load_dotenv()

# Get the bot token and command prefix from environment variables
TOKEN = os.getenv('DISCORD_TOKEN')
PREFIX = os.getenv('COMMAND_PREFIX', '!')

# Set up intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

# Initialize the bot with the specified command prefix and intents
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# Load cogs
@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name} (ID: {bot.user.id})')
    print('------')
    
    # List of cogs to load
    cogs = ['reminder']
    
    for cog in cogs:
        try:
            await bot.load_extension(f'src.cogs.{cog}')
            print(f'✅ Loaded extension: {cog}')
        except Exception as e:
            print(f'❌ Failed to load extension {cog}: {e}')

# Run the bot
bot.run(TOKEN)