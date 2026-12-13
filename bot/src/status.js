// Owner: A
// GET /status: what a person watching the bot wants to see, and the agent doesn't need.
// Kept out of /observe on purpose, so the agent's prompts and the verifier see exactly what they always did.

// Armour points per piece (the vanilla values; netherite and diamond are the same).
const DEFENSE = {
  leather: { helmet: 1, chestplate: 3, leggings: 2, boots: 1 },
  golden: { helmet: 2, chestplate: 5, leggings: 3, boots: 1 },
  chainmail: { helmet: 2, chestplate: 5, leggings: 4, boots: 1 },
  iron: { helmet: 2, chestplate: 6, leggings: 5, boots: 2 },
  diamond: { helmet: 3, chestplate: 8, leggings: 6, boots: 3 },
  netherite: { helmet: 3, chestplate: 8, leggings: 6, boots: 3 }
}
const SLOTS = { head: 5, torso: 6, legs: 7, feet: 8 } // the player inventory's armour slots

function armourPoints (name) {
  if (name === 'turtle_helmet') return 2
  const m = /^([a-z]+)_(helmet|chestplate|leggings|boots)$/.exec(name || '')
  return m && DEFENSE[m[1]] ? DEFENSE[m[1]][m[2]] : 0
}

function status (bot) {
  const worn = {}
  let points = 0
  for (const [slot, i] of Object.entries(SLOTS)) {
    const item = bot.inventory.slots[i]
    worn[slot] = item ? item.name : null
    points += item ? armourPoints(item.name) : 0
  }
  const xp = bot.experience || {}
  return {
    // mineflayer's yaw: radians, 0 = facing north (-Z), growing counter-clockwise seen from above
    yaw: Math.round(bot.entity.yaw * 1000) / 1000,
    pitch: Math.round(bot.entity.pitch * 1000) / 1000,
    armor: { points, max: 20, worn },
    oxygen: typeof bot.oxygenLevel === 'number' ? bot.oxygenLevel : null, // 0-20; 20 = full air
    xp: { level: xp.level ?? 0, points: xp.points ?? 0, progress: Math.round((xp.progress ?? 0) * 1000) / 1000 },
    day: Number(bot.time.day), // days since the world began (world age / 24000)
    time_of_day: bot.time.timeOfDay,
    game_mode: bot.game.gameMode,
    username: bot.username
  }
}

module.exports = { status, armourPoints }
