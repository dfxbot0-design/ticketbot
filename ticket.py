import discord
from discord.ext import commands
from discord.ui import View, Button
import json
import os
import random

# 🔧 Categories and Alliances
CATEGORIES = {
    "⚔️": "Attack-related Issues",
    "💬": "Communication Issues",
    "⚖️": "Rule Violation Report"
}

ALLIANCES = {
    "DFX": 1429637650741989386,
    "GoZ": 1429637748414746744,
    "KoZ": 1429659407524036801,
    "pHx": 1429659552785236038,
    "HOP1": 1429659651871473705,
    "FoZ": 1429659718560776204,
    "ToZ": 1429659803289915505,
    "HDS": 1429659999793057812,
}

CONFIG_FILE = "ticket_config.json"


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}


def save_config(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


# =================================
#        Ticket Creation View
# =================================
class TicketView(View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
        self.add_item(Button(
            label="🎫 Create Ticket",
            style=discord.ButtonStyle.green,
            custom_id="persistent_create_ticket"
        ))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.data.get("custom_id") == "persistent_create_ticket":
            await interaction.response.defer(ephemeral=True)
            await interaction.followup.send(
                "Please choose a category:", view=CategorySelectView(self.bot), ephemeral=True
            )
        return True


# =================================
#        Category Selection
# =================================
class CategorySelectView(View):
    def __init__(self, bot):
        super().__init__(timeout=60)
        self.bot = bot
        for emoji, category in CATEGORIES.items():
            self.add_item(CategoryButton(emoji, category, bot))


class CategoryButton(Button):
    def __init__(self, emoji, category, bot):
        super().__init__(label=category, emoji=emoji, style=discord.ButtonStyle.blurple)
        self.category = category
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await interaction.followup.send(
            "🔰 Select the alliance you wish to contact:",
            view=AllianceSelectView(self.bot, self.category),
            ephemeral=True
        )


# =================================
#        Alliance Selection
# =================================
class AllianceSelectView(View):
    def __init__(self, bot, category):
        super().__init__(timeout=60)
        self.bot = bot
        self.category = category
        for name in ALLIANCES.keys():
            self.add_item(AllianceButton(name, bot, category))


class AllianceButton(Button):
    def __init__(self, alliance, bot, category):
        super().__init__(label=alliance, style=discord.ButtonStyle.gray)
        self.bot = bot
        self.category = category
        self.alliance = alliance

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        member = interaction.user
        role_id = ALLIANCES[self.alliance]
        solver_role = guild.get_role(role_id)

        if not solver_role:
            await interaction.followup.send(
                f"⚠️ The Problem Solver role for `{self.alliance}` does not exist.",
                ephemeral=True
            )
            return

        # Unique ticket name
        random_number = random.randint(1000, 9999)
        ticket_name = f"ticket-{member.name.lower()}-{random_number}"

        ticket_channel = await guild.create_text_channel(
            ticket_name,
            topic=f"{member.name} - {self.alliance} - {self.category}",
            overwrites={
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                member: discord.PermissionOverwrite(view_channel=False),
                solver_role: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            },
        )

        await ticket_channel.send(solver_role.mention)

        view = TicketControlView(self.bot, member)
        embed = discord.Embed(
            title=f"{self.alliance} | {self.category}",
            description=f"{member.mention} created a new ticket.",
            color=discord.Color.green()
        )
        await ticket_channel.send(embed=embed, view=view)
        await interaction.followup.send(
            f"🎫 Ticket created: {ticket_channel.mention}",
            ephemeral=True
        )


# =================================
#        Ticket Control (Claim / Close)
# =================================
class TicketControlView(View):
    def __init__(self, bot, member):
        super().__init__(timeout=None)
        self.bot = bot
        self.member = member
        self.claimed_by = None
        self.add_item(Button(label="🎯 Claim", style=discord.ButtonStyle.green, custom_id="claim"))
        self.add_item(Button(label="🚫 Close", style=discord.ButtonStyle.red, custom_id="close"))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        custom_id = interaction.data.get("custom_id")
        if custom_id == "claim":
            if self.claimed_by:
                await interaction.response.send_message("This ticket has already been claimed.", ephemeral=True)
            else:
                self.claimed_by = interaction.user
                await interaction.channel.set_permissions(self.member, view_channel=True, send_messages=True)
                await interaction.response.send_message(
                    f"🔹 {interaction.user.mention} has claimed this ticket. "
                    f"{self.member.mention}, you can now talk with them.",
                    allowed_mentions=discord.AllowedMentions(users=True)
                )

        elif custom_id == "close":
            await self.close_ticket(interaction)
        return True

    async def close_ticket(self, interaction: discord.Interaction):
        config = load_config()
        log_channel_id = config.get(str(interaction.guild.id), {}).get("log_channel_id")
        log_channel = interaction.guild.get_channel(log_channel_id) if log_channel_id else None

        messages = [m async for m in interaction.channel.history(limit=50, oldest_first=True)]
        embed = discord.Embed(title=f"📜 Ticket Log - {interaction.channel.name}")
        for msg in messages:
            if msg.content:
                embed.add_field(name=msg.author.display_name, value=msg.content[:1000], inline=False)

        if log_channel:
            await log_channel.send(embed=embed)

        await interaction.channel.delete()


# =================================
#        Ticket Cog
# =================================
class Ticket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def ticket(self, ctx):
        """Send the ticket creation message manually."""
        config = load_config()
        ticket_channel_id = config.get(str(ctx.guild.id), {}).get("ticket_channel_id")
        if not ticket_channel_id:
            await ctx.send("Please set the ticket channel using `t!set_ticket_channel #channel`.")
            return

        channel = ctx.guild.get_channel(ticket_channel_id)
        if not channel:
            await ctx.send("The ticket channel does not exist.")
            return

        view = TicketView(self.bot)
        await channel.send("🎟️ Click the button below to create a ticket:", view=view)
        self.bot.add_view(view)

    @commands.command()
    async def set_ticket_channel(self, ctx, channel: discord.TextChannel):
        config = load_config()
        if str(ctx.guild.id) not in config:
            config[str(ctx.guild.id)] = {}
        config[str(ctx.guild.id)]["ticket_channel_id"] = channel.id
        save_config(config)
        await ctx.send(f"🎫 Ticket channel has been set to {channel.mention}.")

    @commands.command()
    async def set_log_channel(self, ctx, channel: discord.TextChannel):
        config = load_config()
        if str(ctx.guild.id) not in config:
            config[str(ctx.guild.id)] = {}
        config[str(ctx.guild.id)]["log_channel_id"] = channel.id
        save_config(config)
        await ctx.send(f"📜 Log channel has been set to {channel.mention}.")

    @commands.command()
    async def close(self, ctx):
        """Close a ticket manually."""
        if ctx.channel.name.startswith("ticket-"):
            config = load_config()
            log_channel_id = config.get(str(ctx.guild.id), {}).get("log_channel_id")
            log_channel = ctx.guild.get_channel(log_channel_id) if log_channel_id else None

            messages = [m async for m in ctx.channel.history(limit=500, oldest_first=True)]
            embed = discord.Embed(title=f"📜 Ticket Log - {ctx.channel.name}")
            for msg in messages:
                if msg.content:
                    embed.add_field(name=msg.author.display_name, value=msg.content[:1000], inline=False)

            if log_channel:
                await log_channel.send(embed=embed)

            await ctx.channel.delete()
        else:
            await ctx.send("This command can only be used inside ticket channels.")

    @commands.command()
    async def claim(self, ctx):
        """Manually claim a ticket if the button doesn't work."""
        if ctx.channel.name.startswith("ticket-"):
            perms = ctx.channel.overwrites_for(ctx.author)
            perms.view_channel = True
            perms.send_messages = True
            await ctx.channel.set_permissions(ctx.author, overwrite=perms)
            await ctx.send(f"🎯 {ctx.author.mention} has manually claimed this ticket.")
        else:
            await ctx.send("This command can only be used inside ticket channels.")


# =================================
#        Setup
# =================================
async def setup(bot):
    await bot.add_cog(Ticket(bot))
    config = load_config()
    for guild_id, data in config.items():
        channel_id = data.get("ticket_channel_id")
        if channel_id:
            guild = bot.get_guild(int(guild_id))
            if guild:
                channel = guild.get_channel(channel_id)
                if channel:
                    view = TicketView(bot)
                    bot.add_view(view)
