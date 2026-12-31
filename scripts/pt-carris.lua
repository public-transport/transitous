-- SPDX-FileCopyrightText: Manuel de Prada Corral
-- SPDX-License-Identifier: AGPL-3.0-or-later

-- all Carris routes have route type 3
-- 51E (Glória funicular) is left out: it is currently a bus on a longer route
local route_type_map = {
    ["12E"] = 0,
    ["15E"] = 0,
    ["18E"] = 0,
    ["24E"] = 0,
    ["25E"] = 0,
    ["28E"] = 0,
    ["53E"] = 7, -- Bica
    ["54E"] = 7, -- Santa Justa lift, GTFS has no type for lifts
    ["55E"] = 7, -- Graça
}

function process_route(route)
    local route_type = route_type_map[route:get_short_name()]
    if route:get_route_type() == 3 and route_type then
        route:set_route_type(route_type)
    end
end
