-- Floats in the fields of tables
local bodies = {}
for i = 1, 5 do bodies[i] = { x = i * 1.5, y = i * 0.7, z = -i * 0.3, vx = 0.01 * i, vy = 0.02, vz = -0.01, mass = 1.0 / i } end
for _ = 1, 100000 do
  for i = 1, #bodies do
    local a = bodies[i]
    for j = i + 1, #bodies do
      local b = bodies[j]
      local dx, dy, dz = a.x - b.x, a.y - b.y, a.z - b.z
      local d2 = dx * dx + dy * dy + dz * dz
      local m = 0.001 / (d2 * math.sqrt(d2))
      a.vx = a.vx - dx * b.mass * m; a.vy = a.vy - dy * b.mass * m; a.vz = a.vz - dz * b.mass * m
      b.vx = b.vx + dx * a.mass * m; b.vy = b.vy + dy * a.mass * m; b.vz = b.vz + dz * a.mass * m
    end
  end
  for _, b in ipairs(bodies) do b.x = b.x + 0.001 * b.vx; b.y = b.y + 0.001 * b.vy; b.z = b.z + 0.001 * b.vz end
end
print(string.format("%.9f", bodies[1].x))
