"""MIMO BOT — bot Discord game bertema kucing & mochi.

Fitur:
- XP otomatis setiap kali anggota mengirim pesan (jeda 60 detik), level,
  dan papan peringkat.
- Peliharaan kucing: adopsi, beri makan, dan ajak main.
- Mini game: memancing, tebak angka, dan suit lawan bot.
- Koin: hadiah harian dan taruhan mini game.

Developer: hasil collabs dari ASHUNA x ZAVIRA.
Token dibaca dari variabel lingkungan DISCORD_TOKEN.
Data pemain disimpan di SQLite.
"""

import os
import random
import sqlite3
import time
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
NAMA_BOT = os.getenv("BOT_NAME", "MIMO BOT")
NAMA_DEVELOPER = os.getenv("DEVELOPER_NAME", "ASHUNA x ZAVIRA")
DB_PATH = Path(os.getenv("DATABASE_PATH", "levels.db"))

XP_MIN, XP_MAX = 15, 25
XP_COOLDOWN_DETIK = 60
HADIAH_HARIAN = 100
SEHARI_DETIK = 24 * 60 * 60
MANCING_COOLDOWN_DETIK = 30 * 60
BIAYA_MAKAN = 20

KUCING = [
    ("🐱", "Mimo"), ("😺", "Mochi"), ("😸", "Boba"), ("😻", "Sakura"),
    ("🙀", "Pudding"), ("😽", "Milk"), ("🐈", "Kuro"), ("🐈‍⬛", "Yuki"),
]
IKAN = [
    ("🐟", "Ikan Mas", 20, 60), ("🐠", "Ikan Tropis", 40, 100),
    ("🐡", "Ikan Buntal", 80, 180), ("🦐", "Udang", 30, 80),
    ("🦀", "Kepiting", 50, 130), ("🐙", "Gurita", 120, 300),
    ("🦑", "Cumi", 90, 220), ("🐋", "Paus Kecil", 300, 700),
]


def koneksi() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def buat_tabel() -> None:
    with koneksi() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pemain (
                guild_id        INTEGER NOT NULL,
                user_id         INTEGER NOT NULL,
                xp              INTEGER NOT NULL DEFAULT 0,
                koin            INTEGER NOT NULL DEFAULT 0,
                xp_terakhir     REAL    NOT NULL DEFAULT 0,
                harian_terakhir REAL    NOT NULL DEFAULT 0,
                mancing_terakhir REAL   NOT NULL DEFAULT 0,
                pet_nama        TEXT,
                pet_emoji       TEXT,
                pet_level       INTEGER NOT NULL DEFAULT 1,
                pet_xp          INTEGER NOT NULL DEFAULT 0,
                pet_kenyang     INTEGER NOT NULL DEFAULT 50,
                ikan_ditangkap  INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )


def ambil_pemain(guild_id: int, user_id: int) -> sqlite3.Row:
    with koneksi() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO pemain (guild_id, user_id) VALUES (?, ?)",
            (guild_id, user_id),
        )
        return conn.execute(
            "SELECT * FROM pemain WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()


def ubah_pemain(guild_id: int, user_id: int, **kolom: object) -> None:
    ambil_pemain(guild_id, user_id)
    assignments = ", ".join(f"{nama} = ?" for nama in kolom)
    with koneksi() as conn:
        conn.execute(
            f"UPDATE pemain SET {assignments} WHERE guild_id = ? AND user_id = ?",
            (*kolom.values(), guild_id, user_id),
        )


def xp_untuk_level(level: int) -> int:
    return 50 * level * (level + 1)


def level_dari_xp(xp: int) -> int:
    level = 0
    while xp >= xp_untuk_level(level + 1):
        level += 1
    return level


class BotDiscord(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        buat_tabel()
        await self.tree.sync()

    async def on_ready(self) -> None:
        print(f"{NAMA_BOT} aktif sebagai {self.user} (ID: {self.user.id})")
        await self.change_presence(
            activity=discord.Game(name=f"{NAMA_BOT} | /peliharaan /mancing")
        )

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        pemain = ambil_pemain(message.guild.id, message.author.id)
        sekarang = time.time()
        if sekarang - pemain["xp_terakhir"] < XP_COOLDOWN_DETIK:
            return
        level_lama = level_dari_xp(pemain["xp"])
        xp_baru = pemain["xp"] + random.randint(XP_MIN, XP_MAX)
        level_baru = level_dari_xp(xp_baru)
        ubah_pemain(message.guild.id, message.author.id,
                    xp=xp_baru, xp_terakhir=sekarang)
        if level_baru > level_lama:
            await message.channel.send(
                f"🎉 Selamat {message.author.mention}, kamu naik ke "
                f"**level {level_baru}**!"
            )


bot = BotDiscord()


def wajib_di_server(interaction: discord.Interaction) -> bool:
    return interaction.guild is not None


async def tolak_di_dm(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        "Perintah ini hanya bisa dipakai di dalam server.", ephemeral=True
    )


@bot.tree.command(name="ping", description="Cek apakah bot aktif")
async def ping(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        f"Pong! Latensi: {round(bot.latency * 1000)} ms"
    )


@bot.tree.command(name="halo", description="Sapa bot")
async def halo(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        f"Halo, {interaction.user.mention}! Aku {NAMA_BOT} 🐱, "
        f"bot hasil collabs dari developer **{NAMA_DEVELOPER}**. "
        "Senang bertemu denganmu!"
    )


@bot.tree.command(name="developer", description="Siapa developer MIMO BOT?")
async def developer(interaction: discord.Interaction) -> None:
    embed = discord.Embed(
        title=f"Developer {NAMA_BOT}: {NAMA_DEVELOPER}",
        description=f"{NAMA_BOT} adalah hasil collabs dari **ASHUNA x ZAVIRA**",
        color=discord.Color.pink(),
    )
    if bot.user is not None:
        embed.set_thumbnail(url=bot.user.display_avatar.url)
    embed.set_footer(text=f"{NAMA_BOT} • Developer: {NAMA_DEVELOPER}")
    foto = Path(__file__).parent / "assets" / "developer-zavira.png"
    if foto.exists():
        embed.set_image(url="attachment://developer-zavira.png")
        await interaction.response.send_message(
            embed=embed, file=discord.File(foto, filename="developer-zavira.png")
        )
    else:
        await interaction.response.send_message(embed=embed)


@bot.tree.command(name="level", description="Lihat level dan XP kamu atau anggota lain")
@app_commands.describe(anggota="Anggota yang ingin dilihat (kosongkan untuk dirimu)")
async def level(interaction: discord.Interaction,
                anggota: discord.Member | None = None) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    target = anggota or interaction.user
    pemain = ambil_pemain(interaction.guild.id, target.id)
    lvl = level_dari_xp(pemain["xp"])
    embed = discord.Embed(title=f"Profil {target.display_name}",
                          color=discord.Color.pink())
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="Level", value=str(lvl), inline=True)
    embed.add_field(name="XP", value=f"{pemain['xp']} / {xp_untuk_level(lvl + 1)}",
                    inline=True)
    embed.add_field(name="Koin", value=f"🪙 {pemain['koin']:,}", inline=True)
    if pemain["pet_nama"]:
        embed.add_field(
            name="Peliharaan",
            value=f"{pemain['pet_emoji']} {pemain['pet_nama']} (level {pemain['pet_level']})",
            inline=True,
        )
    embed.add_field(name="Ikan ditangkap", value=f"🎣 {pemain['ikan_ditangkap']}",
                    inline=True)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="leaderboard", description="10 pemain dengan XP tertinggi")
async def leaderboard(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    with koneksi() as conn:
        baris = conn.execute(
            "SELECT user_id, xp FROM pemain WHERE guild_id = ? "
            "ORDER BY xp DESC LIMIT 10",
            (interaction.guild.id,),
        ).fetchall()
    if not baris:
        await interaction.response.send_message("Belum ada pemain terdaftar.")
        return
    medali = ["🥇", "🥈", "🥉"]
    teks = "\n".join(
        f"{medali[i] if i < 3 else f'{i + 1}.'} <@{r['user_id']}> — "
        f"level {level_dari_xp(r['xp'])} ({r['xp']} XP)"
        for i, r in enumerate(baris)
    )
    embed = discord.Embed(title=f"🏆 Leaderboard {NAMA_BOT}",
                          description=teks, color=discord.Color.gold())
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="harian", description="Ambil 100 koin gratis setiap hari")
async def harian(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    sekarang = time.time()
    sisa = SEHARI_DETIK - (sekarang - pemain["harian_terakhir"])
    if sisa > 0:
        jam, menit = int(sisa // 3600), int(sisa % 3600 // 60)
        await interaction.response.send_message(
            f"Kamu sudah mengambil hadiah hari ini. Coba lagi dalam {jam} jam {menit} menit.",
            ephemeral=True,
        )
        return
    ubah_pemain(interaction.guild.id, interaction.user.id,
                koin=pemain["koin"] + HADIAH_HARIAN, harian_terakhir=sekarang)
    await interaction.response.send_message(
        f"🪙 Kamu mendapat **{HADIAH_HARIAN} koin**! "
        f"Saldo sekarang: **{pemain['koin'] + HADIAH_HARIAN:,} koin**."
    )


@bot.tree.command(name="tambahkoin", description="Tambah koin anggota (khusus admin)")
@app_commands.describe(anggota="Anggota yang diberi koin", jumlah="Jumlah koin")
@app_commands.checks.has_permissions(manage_guild=True)
async def tambahkoin(interaction: discord.Interaction,
                     anggota: discord.Member, jumlah: int) -> None:
    pemain = ambil_pemain(interaction.guild.id, anggota.id)
    ubah_pemain(interaction.guild.id, anggota.id, koin=pemain["koin"] + jumlah)
    await interaction.response.send_message(
        f"🪙 {anggota.mention} mendapat **{jumlah:,} koin**."
    )


@bot.tree.command(name="peliharaan", description="Adopsi / lihat kucing peliharaanmu")
async def peliharaan(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    if not pemain["pet_nama"]:
        emoji, nama = random.choice(KUCING)
        ubah_pemain(interaction.guild.id, interaction.user.id,
                    pet_nama=nama, pet_emoji=emoji)
        await interaction.response.send_message(
            f"🎉 Kamu mengadopsi {emoji} **{nama}**! "
            "Beri makan dengan `/beri-makan` dan ajak main dengan `/main`."
        )
        return
    embed = discord.Embed(
        title=f"{pemain['pet_emoji']} {pemain['pet_nama']}",
        description=(
            f"Level {pemain['pet_level']} • XP {pemain['pet_xp']}/"
            f"{pemain['pet_level'] * 100}\n"
            f"Kekenyangan: {'🍗' * (pemain['pet_kenyang'] // 20)}"
            f" ({pemain['pet_kenyang']}/100)"
        ),
        color=discord.Color.pink(),
    )
    await interaction.response.send_message(embed=embed)


def tambah_xp_pet(guild_id: int, user_id: int, xp: int) -> str:
    pemain = ambil_pemain(guild_id, user_id)
    pet_xp = pemain["pet_xp"] + xp
    pet_level = pemain["pet_level"]
    naik = ""
    while pet_xp >= pet_level * 100:
        pet_xp -= pet_level * 100
        pet_level += 1
        naik = f"\n🎉 {pemain['pet_emoji']} **{pemain['pet_nama']}** naik ke level {pet_level}!"
    ubah_pemain(guild_id, user_id, pet_xp=pet_xp, pet_level=pet_level)
    return naik


@bot.tree.command(name="beri-makan", description=f"Beri makan kucingmu ({BIAYA_MAKAN} koin)")
async def beri_makan(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    if not pemain["pet_nama"]:
        await interaction.response.send_message(
            "Kamu belum punya peliharaan. Adopsi dulu dengan `/peliharaan`.",
            ephemeral=True)
        return
    if pemain["koin"] < BIAYA_MAKAN:
        await interaction.response.send_message(
            f"Koinmu tidak cukup, perlu {BIAYA_MAKAN} koin.", ephemeral=True)
        return
    ubah_pemain(interaction.guild.id, interaction.user.id,
                koin=pemain["koin"] - BIAYA_MAKAN,
                pet_kenyang=min(100, pemain["pet_kenyang"] + 30))
    naik = tambah_xp_pet(interaction.guild.id, interaction.user.id, 25)
    await interaction.response.send_message(
        f"🍗 {pemain['pet_emoji']} **{pemain['pet_nama']}** makan dengan lahap!{naik}"
    )


@bot.tree.command(name="main", description="Ajak kucingmu bermain")
async def main_pet(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    if not pemain["pet_nama"]:
        await interaction.response.send_message(
            "Kamu belum punya peliharaan. Adopsi dulu dengan `/peliharaan`.",
            ephemeral=True)
        return
    if pemain["pet_kenyang"] < 10:
        await interaction.response.send_message(
            f"{pemain['pet_emoji']} **{pemain['pet_nama']}** lapar, beri makan dulu ya.",
            ephemeral=True)
        return
    hadiah = random.randint(5, 30)
    ubah_pemain(interaction.guild.id, interaction.user.id,
                pet_kenyang=pemain["pet_kenyang"] - 10,
                koin=pemain["koin"] + hadiah)
    naik = tambah_xp_pet(interaction.guild.id, interaction.user.id, 15)
    await interaction.response.send_message(
        f"🧶 Kamu bermain dengan {pemain['pet_emoji']} **{pemain['pet_nama']}** "
        f"dan menemukan **{hadiah} koin**!{naik}"
    )


@bot.tree.command(name="mancing", description="Memancing ikan untuk dijual jadi koin")
async def mancing(interaction: discord.Interaction) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    sekarang = time.time()
    sisa = MANCING_COOLDOWN_DETIK - (sekarang - pemain["mancing_terakhir"])
    if sisa > 0:
        await interaction.response.send_message(
            f"🎣 Ikan masih malu-malu. Coba lagi dalam {int(sisa // 60)} menit.",
            ephemeral=True)
        return
    emoji, nama, min_harga, maks_harga = random.choice(IKAN)
    harga = random.randint(min_harga, maks_harga)
    ubah_pemain(interaction.guild.id, interaction.user.id,
                koin=pemain["koin"] + harga, mancing_terakhir=sekarang,
                ikan_ditangkap=pemain["ikan_ditangkap"] + 1)
    await interaction.response.send_message(
        f"🎣 Kamu menangkap {emoji} **{nama}** dan menjualnya seharga "
        f"**{harga} koin**! Saldo: **{pemain['koin'] + harga:,} koin**."
    )


@bot.tree.command(name="tebak", description="Tebak angka 1-10, menang dapat 5x taruhan")
@app_commands.describe(angka="Angka tebakanmu (1-10)", taruhan="Jumlah taruhan koin")
async def tebak(interaction: discord.Interaction, angka: int, taruhan: int) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    if not 1 <= angka <= 10 or taruhan <= 0:
        await interaction.response.send_message(
            "Angka harus 1-10 dan taruhan harus lebih dari 0.", ephemeral=True)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    if pemain["koin"] < taruhan:
        await interaction.response.send_message(
            "Koinmu tidak cukup untuk taruhan itu.", ephemeral=True)
        return
    jawaban = random.randint(1, 10)
    if angka == jawaban:
        hadiah = taruhan * 5
        ubah_pemain(interaction.guild.id, interaction.user.id,
                    koin=pemain["koin"] - taruhan + hadiah)
        await interaction.response.send_message(
            f"🎯 Tepat! Angkanya **{jawaban}**. Kamu menang **{hadiah:,} koin**!")
    else:
        ubah_pemain(interaction.guild.id, interaction.user.id,
                    koin=pemain["koin"] - taruhan)
        await interaction.response.send_message(
            f"😿 Sayang sekali, angkanya **{jawaban}**. Kamu kehilangan {taruhan:,} koin.")


@bot.tree.command(name="suit", description="Suit batu-gunting-kertas lawan bot")
@app_commands.describe(pilihan="Pilihanmu", taruhan="Jumlah taruhan koin")
@app_commands.choices(pilihan=[
    app_commands.Choice(name="🪨 Batu", value="batu"),
    app_commands.Choice(name="✂️ Gunting", value="gunting"),
    app_commands.Choice(name="📄 Kertas", value="kertas"),
])
async def suit(interaction: discord.Interaction,
               pilihan: app_commands.Choice[str], taruhan: int) -> None:
    if not wajib_di_server(interaction):
        await tolak_di_dm(interaction)
        return
    if taruhan <= 0:
        await interaction.response.send_message(
            "Taruhan harus lebih dari 0.", ephemeral=True)
        return
    pemain = ambil_pemain(interaction.guild.id, interaction.user.id)
    if pemain["koin"] < taruhan:
        await interaction.response.send_message(
            "Koinmu tidak cukup untuk taruhan itu.", ephemeral=True)
        return
    emoji = {"batu": "🪨", "gunting": "✂️", "kertas": "📄"}
    bot_pilih = random.choice(list(emoji))
    menang = {("batu", "gunting"), ("gunting", "kertas"), ("kertas", "batu")}
    if pilihan.value == bot_pilih:
        hasil, saldo = "Seri! Taruhanmu kembali.", pemain["koin"]
    elif (pilihan.value, bot_pilih) in menang:
        hasil = f"Kamu menang **{taruhan * 2:,} koin**! 🎉"
        saldo = pemain["koin"] + taruhan
    else:
        hasil = f"Kamu kalah {taruhan:,} koin. 😿"
        saldo = pemain["koin"] - taruhan
    ubah_pemain(interaction.guild.id, interaction.user.id, koin=saldo)
    await interaction.response.send_message(
        f"Kamu {emoji[pilihan.value]} vs {NAMA_BOT} {emoji[bot_pilih]} — {hasil}")


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit(
            "DISCORD_TOKEN belum diatur. Isi token bot dari Discord Developer Portal.")
    bot.run(TOKEN)
