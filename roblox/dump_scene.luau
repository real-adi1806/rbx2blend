-- SPDX-License-Identifier: GPL-3.0-or-later
--[[
dump_scene.luau: write a Roblox Studio scene to an rbx-dump-1 JSON file for rbx2blend.

How to run: start the receiver on the same computer (  ./rbx2blend receive --dir dumps  ), open your
place in Studio, open View > Command Bar, paste this whole file into it and press Enter. The receiver
prints "saved dumps/scene.json". Edit the settings just below first if you need to.

What it writes: every BasePart (shape, size, CFrame, colour, material, transparency, reflectance,
and simple SpecialMesh shapes), Motor6D joints, welds, Point, Spot and Surface lights, the current
camera, the sun direction from Lighting, and optionally a few seconds of per-frame motion.
What it does not write: MeshPart, Union and FileMesh geometry (each becomes a box of its size), Decals,
Textures, SurfaceAppearance, SurfaceGuis, Terrain, particles and Beams. It reads the place and changes
nothing, except that a MOTION step function moves whatever it moves.
]]

-- ------------------------------------------------------------------------------------------- settings
local NAME = "scene"   -- the receiver saves <NAME>.json
local SEND = "post"    -- "post" sends to the receiver; "print" prints pieces to Output (rbx2blend join)
local PORT = 34873     -- must match  rbx2blend receive --port
local ROOT = nil       -- nil: the selected objects, or all of Workspace when nothing is selected
local MOTION = nil     -- nil: a still scene. To record motion, use one of the two forms below.
--[[
Step mode (Edit mode): your function puts the scene in its state at time t; it is called once per frame,
then once more with t = 0 at the end.
  MOTION = { mode = "step", seconds = 2, fps = 30, step = function(t, frame)
      workspace.Spinner.CFrame = CFrame.new(0, 4, 0) * CFrame.Angles(0, t * math.pi, 0)
  end }
Live mode (start Run, then use the Command Bar on the server): records whatever moves, in real time.
  MOTION = { mode = "live", seconds = 3, fps = 30 }
Add  camera = false  to leave the camera out of the motion (live mode leaves it out by default).
]]

-- ------------------------------------------------------------------------------------------- helpers
local HttpService = game:GetService("HttpService")
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local PIECE_POST, PIECE_PRINT = 400000, 3000

local function r(x, k)
	k = k or 100000
	return math.floor(x * k + 0.5) / k
end
local function cf(c)
	local t = { c:GetComponents() }
	for i = 1, 12 do
		t[i] = r(t[i])
	end
	return t
end
local function vec(v)
	return { r(v.X), r(v.Y), r(v.Z) }
end
local function rgb(c)
	return { r(c.R, 10000), r(c.G, 10000), r(c.B, 10000) }
end
local function same(a, b)
	local A, B = { a:GetComponents() }, { b:GetComponents() }
	for i = 1, 12 do
		if math.abs(A[i] - B[i]) > 1e-4 then
			return false
		end
	end
	return true
end

-- every path is unique: a second "Workspace.Model.Part" becomes "Workspace.Model.Part #2"
local pathOf, used = {}, {}
local function pathFor(inst)
	local p = pathOf[inst]
	if p then
		return p
	end
	local base = inst:GetFullName()
	p = base
	local n = 1
	while used[p] do
		n = n + 1
		p = base .. " #" .. n
	end
	used[p] = true
	pathOf[inst] = p
	return p
end

local function shapeOf(p)
	if p:IsA("Part") then
		return p.Shape.Name -- Block, Ball, Cylinder, Wedge or CornerWedge
	elseif p:IsA("WedgePart") then
		return "Wedge"
	elseif p:IsA("CornerWedgePart") then
		return "CornerWedge"
	elseif p:IsA("TrussPart") then
		return "Block"
	end
	return "Mesh" -- MeshPart, UnionOperation, NegateOperation, IntersectOperation
end

local function meshOf(p)
	local m = p:FindFirstChildWhichIsA("DataModelMesh")
	if not m then
		return nil
	end
	local t = "FileMesh"
	if m:IsA("SpecialMesh") then
		t = m.MeshType.Name
	elseif m:IsA("BlockMesh") then
		t = "Brick"
	elseif m:IsA("CylinderMesh") then
		t = "Cylinder"
	end
	return { type = t, scale = vec(m.Scale), offset = vec(m.Offset) }
end

-- ------------------------------------------------------------------------------------------- collect
local roots = {}
if ROOT then
	roots = { ROOT }
else
	local ok, sel = pcall(function()
		return game:GetService("Selection"):Get()
	end)
	roots = (ok and #sel > 0) and sel or { workspace }
end
local all, seen = {}, {}
local function add(d)
	if not seen[d] then
		seen[d] = true
		table.insert(all, d)
	end
end
for _, root in ipairs(roots) do
	add(root)
	for _, d in ipairs(root:GetDescendants()) do
		add(d)
	end
end

local out = { format = "rbx-dump-1", place = game.Name, parts = {}, motors = {}, welds = {}, lights = {},
	warnings = {} }
local partInsts, restCF = {}, {}
local skipped = { decals = 0, meshes = 0, surfaceAppearance = 0 }

for _, d in ipairs(all) do
	if d:IsA("BasePart") and not d:IsA("Terrain") then
		local entry = { path = pathFor(d), name = d.Name, class = d.ClassName, shape = shapeOf(d),
			size = vec(d.Size), cframe = cf(d.CFrame), color = rgb(d.Color), material = d.Material.Name,
			transparency = r(d.Transparency, 1000), reflectance = r(d.Reflectance, 1000), anchored = d.Anchored,
			mesh = meshOf(d) }
		table.insert(out.parts, entry)
		table.insert(partInsts, d)
		table.insert(restCF, d.CFrame)
		if entry.shape == "Mesh" or (entry.mesh and entry.mesh.type == "FileMesh") then
			skipped.meshes = skipped.meshes + 1
		end
	elseif d:IsA("Motor6D") and d.Part0 and d.Part1 then
		table.insert(out.motors, { path = pathFor(d), name = d.Name, part0 = pathFor(d.Part0),
			part1 = pathFor(d.Part1), c0 = cf(d.C0), c1 = cf(d.C1) })
	elseif (d:IsA("JointInstance") or d:IsA("WeldConstraint")) and d.Part0 and d.Part1 then
		table.insert(out.welds, { class = d.ClassName, part0 = pathFor(d.Part0), part1 = pathFor(d.Part1) })
	elseif d:IsA("Light") then
		local host, offset = d.Parent, nil
		if host and host:IsA("Attachment") then
			offset = cf(host.CFrame)
			host = host.Parent
		end
		if host and host:IsA("BasePart") then
			local l = { class = d.ClassName, part = pathFor(host), brightness = d.Brightness, color = rgb(d.Color),
				enabled = d.Enabled, shadows = d.Shadows, offset = offset }
			if d:IsA("PointLight") or d:IsA("SpotLight") or d:IsA("SurfaceLight") then
				l.range = d.Range
			end
			if d:IsA("SpotLight") or d:IsA("SurfaceLight") then
				l.angle = d.Angle
				l.face = d.Face.Name
			end
			table.insert(out.lights, l)
		end
	elseif d:IsA("Decal") then -- Texture is a Decal too
		skipped.decals = skipped.decals + 1
	elseif d:IsA("SurfaceAppearance") then
		skipped.surfaceAppearance = skipped.surfaceAppearance + 1
	end
end
if skipped.meshes > 0 then
	table.insert(out.warnings, skipped.meshes .. " MeshPart, Union or FileMesh part(s) are boxes of their size")
end
if skipped.decals + skipped.surfaceAppearance > 0 then
	table.insert(out.warnings, (skipped.decals + skipped.surfaceAppearance) .. " Decal, Texture or SurfaceAppearance object(s) not copied")
end

local cam = workspace.CurrentCamera
out.camera = { cframe = cf(cam.CFrame), fov = r(cam.FieldOfView, 1000), fov_mode = cam.FieldOfViewMode.Name,
	viewport = { cam.ViewportSize.X, cam.ViewportSize.Y } }
out.lighting = { sun_direction = vec(Lighting:GetSunDirection()), brightness = Lighting.Brightness,
	ambient = rgb(Lighting.Ambient), outdoor_ambient = rgb(Lighting.OutdoorAmbient), clock_time = Lighting.ClockTime }

-- ------------------------------------------------------------------------------------------- motion
local function sample(frames, cams, f)
	local row = {}
	for i, p in ipairs(partInsts) do
		row[i] = p.CFrame
	end
	frames[f] = row
	cams[f] = { cam.CFrame, cam.FieldOfView }
end

local function record(m)
	local n = math.max(1, math.floor(m.seconds * m.fps + 0.5))
	local frames, cams = {}, {}
	if m.mode == "step" then
		local camCF, camFov = cam.CFrame, cam.FieldOfView
		local ok, err = pcall(function()
			for f = 0, n - 1 do
				m.step(f / m.fps, f)
				sample(frames, cams, f + 1)
			end
		end)
		pcall(m.step, 0, 0)
		cam.CFrame, cam.FieldOfView = camCF, camFov
		if not ok then
			error("MOTION.step failed: " .. tostring(err))
		end
	elseif m.mode == "live" then
		local f, t0 = 0, os.clock()
		local conn = RunService.Heartbeat:Connect(function()
			local t = os.clock() - t0
			while f < n and t >= f / m.fps do -- a slow frame repeats the latest state
				f = f + 1
				sample(frames, cams, f)
			end
		end)
		while f < n do
			task.wait()
		end
		conn:Disconnect()
	else
		error("MOTION.mode must be \"step\" or \"live\"")
	end
	local tracked, paths = {}, {}
	for i in ipairs(partInsts) do
		for f = 1, n do
			if not same(frames[f][i], restCF[i]) then
				table.insert(tracked, i)
				table.insert(paths, out.parts[i].path)
				break
			end
		end
	end
	local rows = {}
	for f = 1, n do
		local row = {}
		for _, i in ipairs(tracked) do
			for _, v in ipairs(cf(frames[f][i])) do
				table.insert(row, v)
			end
		end
		rows[f] = row
	end
	local motion = { fps = m.fps, frames = n, parts = paths, cframes = rows }
	local withCamera = m.camera
	if withCamera == nil then
		withCamera = m.mode == "step"
	end
	if withCamera then
		motion.camera = {}
		for f = 1, n do
			local c = cf(cams[f][1])
			table.insert(c, r(cams[f][2], 1000))
			motion.camera[f] = c
		end
	end
	return motion
end

if MOTION then
	out.motion = record(MOTION)
end

-- ------------------------------------------------------------------------------------------- send
-- pieces never split a UTF-8 character
local function pieces(s, size)
	local t, i = {}, 1
	while i <= #s do
		local j = math.min(#s, i + size - 1)
		while j < #s and j > i do
			local b = string.byte(s, j + 1)
			if b < 128 or b >= 192 then
				break
			end
			j = j - 1
		end
		table.insert(t, string.sub(s, i, j))
		i = j + 1
	end
	return t
end

local json = HttpService:JSONEncode(out)
local reply = ""
if SEND == "post" then
	local list = pieces(json, PIECE_POST)
	for k, text in ipairs(list) do
		local url = string.format("http://127.0.0.1:%d/%s/%d/%d", PORT, NAME, k, #list)
		local ok, res = pcall(function()
			return HttpService:PostAsync(url, text, Enum.HttpContentType.TextPlain)
		end)
		if not ok then
			error("POST failed: " .. tostring(res) .. ". Is 'rbx2blend receive' running? If it is, try turning on Game Settings > Security > Allow HTTP Requests (an untested guess). Or set SEND = \"print\".")
		end
		reply = res
	end
else
	local list = pieces(json, PIECE_PRINT)
	for k, text in ipairs(list) do
		print(string.format("RBX2B %s %d/%d %d %s", NAME, k, #list, #text, text))
	end
	reply = "printed " .. #list .. " piece(s); copy the Output to a file and run: rbx2blend join <file>"
end
local motionNote = out.motion and string.format(", %d frames of motion for %d parts", out.motion.frames,
	#out.motion.parts) or ""
print(string.format("rbx2blend: %s | %d parts, %d motors, %d welds, %d lights%s, %d warning(s)%s", reply, #out.parts,
	#out.motors, #out.welds, #out.lights, motionNote, #out.warnings,
	#out.warnings > 0 and (": " .. table.concat(out.warnings, "; ")) or ""))
