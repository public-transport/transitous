-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

local route_type_map = {
    ["EC"] = 102,
    ["IC"] = 102,
    ["ICS"] = 102,
    ["MV"] = 102, -- international train
    ["D"] = 102,
    ["EN"] = 105,
}

function process_route(route)
    if route:get_route_type() ~= GTFS_RAIL then
        return
    end
    local route_type = route_type_map[route:get_short_name():match("^(%a+) ")]
    if route_type then
        route:set_route_type(route_type)
    end
end
