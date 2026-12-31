-- SPDX-FileCopyrightText: Manuel de Prada Corral
-- SPDX-License-Identifier: AGPL-3.0-or-later

-- route short name, target route type
local route_type_map = {
    ["AP"] = 101, -- Alfa Pendular
    ["IC"] = 102, -- Intercidades
    ["IR"] = 103,
    ["R"] = 106,
}

function process_route(route)
    local route_type = route_type_map[route:get_short_name()]
    if route:get_route_type() == 2 and route_type then
        route:set_route_type(route_type)
    end
end
