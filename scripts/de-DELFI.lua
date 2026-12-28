-- SPDX-FileCopyrightText: Felix Gündling <felixguendling@gmail.com>
-- SPDX-License-Identifier: AGPL-3.0-or-later

local colors = require 'scripts.de-delfi-colors'

function is_number(str)
  return not (str == "" or str:find("%D"))
end

function remove_leading_zeros(str)
  return string.format("%d", tonumber(str))
end

-- route short names that are operated as EuroCity Express (all have route_type 102)
local ece_route_short_names = {
    "20", -- Hamburg - Frankfurt - Basel
    "75", -- Hamburg - Padborg - København
    "85", -- Frankfurt - Zürich - Milano
    "88"  -- München - Lindau - Zürich
}

function contains(list, value)
  for _,v in ipairs(list) do
    if v == value then
      return true
    end
  end
  return false
end

-- routes from international operators that need their display names fixed
-- { source route type, route name }
local intl_name_map = {
    { 102, "EC" },
    { 102, "IC" },
    { 101, "ICE" },
    { 102, "NJ" },
    { 101, "RJ" },
    { 102, "RJX" },
    { 101, "THA" },
}

-- Cross-border regional train lines that cz-CZPTT carries from end to end.
-- Lines that run further into Germany (e.g. L7, RE2, RB95) have to stay:
-- the Czech national feed ends at the first stations behind the border.
local cz_cross_border_lines = {
    ["DB Regio AG Südost"] = {
        ["U28"] = true, -- Rumburk - Sebnitz - Bad Schandau - Děčín
    },
    ["Die Länderbahn GmbH"] = {
        ["T7"] = true, -- Chomutov - Vejprty - Cranzahl
    },
    ["trilex - Die Länderbahn GmbH DLB1"] = {
        ["T9"] = true, -- Liberec - Zittau - Mikulášovice
    },
}

-- Regional trains that are already in the Czech national feed.
-- Long-distance trains have to stay: DELFI splits them into one trip per operator,
-- so removing the Czech part would break up direct connections like Berlin - Praha.
function is_in_czech_feed(route)
  if route:get_route_type() ~= 106 then
    return false
  end
  local agency_name = route:get_agency():get_name()
  local lines = cz_cross_border_lines[agency_name]
  return agency_name == 'Ceske Drahy' or (lines ~= nil and lines[route:get_short_name()] == true)
end

function process_trip(trip)
  if trip:get_route():get_agency():get_name() == 'DB Fernverkehr AG' and is_number(trip:get_short_name()) then
    -- Format trip_short_name=`00123` to train number 123
    if trip:get_route():get_route_type() == 101 then
      trip:set_short_name('ICE ' .. remove_leading_zeros(trip:get_short_name()))
      trip:set_display_name(trip:get_short_name())
    elseif trip:get_route():get_route_type() == 102 then
      local prefix = 'IC '
      if contains(ece_route_short_names, trip:get_route():get_short_name()) then
        prefix = 'ECE '
      end
      trip:set_short_name(prefix .. remove_leading_zeros(trip:get_short_name()))
      trip:set_display_name(trip:get_short_name())
    end
  else
    -- international operators without line names in the route short name
    for _,m in ipairs(intl_name_map) do
      if trip:get_route():get_route_type() == m[1] and trip:get_route():get_short_name() == m[2] then
        trip:set_short_name(trip:get_route():get_short_name() .. ' ' .. remove_leading_zeros(trip:get_short_name()))
        trip:set_display_name(trip:get_short_name())
      end
    end
    if trip:get_route():get_agency():get_name() == 'FlixTrain-de' or trip:get_route():get_agency():get_name() == 'SNCF' then
        trip:set_compulsory_reservation(true)
    elseif trip:get_route():get_agency():get_name() == "HEAG mobiBus GmbH + Co. KG" and trip:get_route():get_short_name() == "AIR" then
        trip:set_compulsory_reservation(true)
        trip:set_route_type(203)
    end
  end

  if trip:get_route():get_route_type() == 106 and is_number(trip:get_short_name()) then
    trip:set_display_name(trip:get_route():get_short_name() .. ' (' .. remove_leading_zeros(trip:get_short_name()) .. ')')
  end
end

function process_agency(agency)
  if agency:get_url() == "https://www.delfi.de" then
    agency:set_url("")
  end
end

function process_route(route)
    if is_in_czech_feed(route) then
      return false
    end

    local agency_name = route:get_agency():get_name()
    local route_name = route:get_short_name()
    -- Tram D Strasbourg - Kehl: already in the French feed of the CTS, with all its stops
    if agency_name == 'Offenburg' and route_name == 'D' and route:get_route_type() == 0 then
      return false
    end
    -- Change SkyTrain Düsseldorf to its full name
    if  route:get_short_name() == 'SkyT' then
        route:set_short_name("SkyTrain")
        route:set_route_type(405) --monorail under extended GTFS route types
    end
    -- Change Dortmund H-Bahn to route_type 405
    if agency_name == 'Dortmunder Stadtwerke Hochbahn' then
      route:set_route_type(405)
    end
    -- Change Wuppertaler Schwebebahn to route_type
    if agency_name == 'Schwebebahn' and route_name == '60' then
      route:set_route_type(405)
    end
	-- remove spaces from route name for matching
	route_name = route_name:gsub("%s+", "")
	local original_route_color = route:get_color()
	local original_route_text_color = route:get_text_color()
    if (original_route_color == 0 or original_route_text_color == 0) and colors[agency_name] and colors[agency_name][route_name] then
        local colors = colors[agency_name][route_name]
        route:set_color(colors.color)
        route:set_text_color(colors.text_color)
    end
end