-- SPDX-FileCopyrightText: Traines
-- SPDX-License-Identifier: CC0-1.0

-- Baku and Yerevan night trains
local night_train_agencies = {
    ["Azerbaijan Railways"] = true,
    ["South Caucasus Railway"] = true,
}

function process_route(route)
    if night_train_agencies[route:get_agency():get_name()] and route:get_route_type() == GTFS_RAIL then
        route:set_route_type(SLEEPER_RAIL_SERVICE)
    end
end
