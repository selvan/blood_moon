-- 20,000 particles with the `simd` library: gravity, a floor to bounce off, and a camera.
-- Run with: bloodmoon run examples/particles.lua

local COUNT, FRAMES, DT = 20000, 240, 1 / 120

-- Everything is made once. The frames below create nothing.
local x, y = simd.f32(COUNT), simd.f32(COUNT, 10)
local vx, vy = simd.f32(COUNT), simd.f32(COUNT)
local above = simd.f32(COUNT)
for i = 1, COUNT do
  x[i], vx[i], vy[i] = math.random() * 100, math.random() * 20 - 10, math.random() * 10
end

local corners = simd.f32 { 0, 0, 0, 1, 100, 0, 0, 1, 0, 50, 0, 1, 100, 50, 0, 1 }
local seen = simd.f32(#corners)
local projection = simd.mat4():perspective(math.rad(60), 16 / 9, 0.1, 500)
local view, camera = simd.mat4(), simd.mat4()

local function frame(time)
  vy:add(-9.81 * DT)
  x:add_scaled(vx, DT):clamp(0, 100)
  y:add_scaled(vy, DT)
  -- What is below the floor comes back up: y becomes |y|, and only those lose speed.
  above:copy(y):mul(1e6):clamp(-0.8, 1)
  vy:mul(above)
  y:abs()

  view:look_at(50 + math.sin(time) * 10, 25, 120, 50, 25, 0)
  camera:mul(projection, view)
  seen:copy(corners):transform(camera)
end

frame(0)
collectgarbage()
local before = collectgarbage("count")
local start = os.clock()
for i = 1, FRAMES do frame(i * DT) end
local ms = (os.clock() - start) / FRAMES * 1000
local garbage = (collectgarbage("count") - before) * 1024 / FRAMES

print(("%d particles, %d frames"):format(COUNT, FRAMES))
print(("%.3f ms per frame, of 8.3 ms at 120 frames a second"):format(ms))
print(("%.1f bytes of garbage per frame"):format(garbage))
print(("height: %.2f to %.2f, average %.2f"):format(y:lowest(), y:highest(), y:sum() / COUNT))
