-- `engine.*` looks like any library. Each call waits until the program has an answer.
local function player()
    for frame = 1, 40 do
        engine.draw("player", frame, engine.wave(frame) // 1)
        coroutine.yield() -- until the next frame
    end
end

local function loader()
    print("loading")
    -- Both files load at the same time, and the player keeps moving.
    local level = task.scope(function(s)
        local map = s:spawn(function() return engine.load("map") end)
        local sounds = s:spawn(function() return engine.load("sounds") end)
        return map:await() .. " and " .. sounds:await()
    end)
    print("loaded: " .. level)
    print("an unknown file:", pcall(engine.load, ""))
end

-- Runs on another thread, so the player keeps moving here too.
local function find_path(size)
    local best = 0
    for i = 1, size do best = (best * 31 + i) % 1000003 end
    return { steps = size, last = best }
end

local function thinker()
    local path = task.scope(function(s)
        return s:spawn({ kind = "compute" }, find_path, 10000000):await()
    end)
    print("a path of " .. path.steps .. " steps")
end

return player, loader, thinker
