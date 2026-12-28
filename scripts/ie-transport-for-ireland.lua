-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- route and agency ids change between feed versions, long names don't
local intercity = {
    ["Dublin - Belfast"] = true,
    ["Belfast - Dublin"] = true,
    ["Dublin - Cork"] = true,
    ["Dublin - Europort"] = true,
    ["Dublin - Galway"] = true,
    ["Dublin - Limerick"] = true,
    ["Dublin - Limerick via Nenagh"] = true,
    ["Dublin - Sligo"] = true,
    ["Dublin - Tralee"] = true,
    ["Dublin - Waterford"] = true,
    ["Dublin - Westport"] = true,
}

function process_route(route)
    if route:get_route_type() ~= GTFS_RAIL then
        return
    end
    local name = route:get_long_name():gsub(" %- Inbound$", ""):gsub(" %- Outbound$", "")
    if intercity[name] then
        route:set_route_type(LONG_DISTANCE_TRAINS_SERVICE)
    end
end
