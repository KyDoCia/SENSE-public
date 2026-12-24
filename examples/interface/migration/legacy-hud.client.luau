-- Example legacy scripted UI for SENSE Interface Migration.
-- This file is a demonstration, not a Roblox production UI.
local Players = game:GetService("Players")
local playerGui = Players.LocalPlayer:WaitForChild("PlayerGui")

local hud = Instance.new("ScreenGui")
hud.Name = "LegacyStudsHUD"
hud.ResetOnSpawn = false
hud.IgnoreGuiInset = false
hud.Parent = playerGui

local panel = Instance.new("Frame")
panel.Name = "CounterPanel"
panel.Parent = hud
panel.Size = UDim2.fromOffset(240, 85)
panel.Position = UDim2.fromScale(0.04, 0.05)
panel.BackgroundColor3 = Color3.fromRGB(22, 35, 59)

local radius = Instance.new("UICorner")
radius.Name = "Rounded"
radius.Parent = panel
radius.CornerRadius = UDim.new(0, 12)

local count = Instance.new("TextLabel")
count.Name = "StudsCount"
count.Parent = panel
count.Size = UDim2.new(1, 0, 0.5, 0)
count.Text = "Studs: 0"
count.TextColor3 = Color3.fromRGB(255, 255, 255)
count.BackgroundTransparency = 1
count.Font = Enum.Font.GothamBold

local gain = Instance.new("TextButton")
gain.Name = "GainButton"
gain.Parent = panel
gain.Position = UDim2.fromScale(0.1, 0.55)
gain.Size = UDim2.fromScale(0.8, 0.35)
gain.Text = "Gain 1 Stud"
gain.BackgroundColor3 = Color3.fromRGB(26, 183, 255)
gain.Font = Enum.Font.GothamBold

-- All runtime behavior and state below must remain in the controller.
local studs = 0
gain.Activated:Connect(function()
    studs += 1
    count.Text = "Studs: " .. tostring(studs)
end)
