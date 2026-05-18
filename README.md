Overview

The DEA APPEIT Buffer Conflict Analysis Tool is an ArcGIS Pro script tool developed to support preliminary BEAD environmental and permitting review. The tool compares a proposed fiber route against APPEIT-related environmental, infrastructure, federal land, cultural, floodplain/wetland, and permitting datasets that are loaded in the active ArcGIS Pro map.

The purpose of the tool is to identify where the proposed route buffer overlaps with APPEIT resource layers and produce both GIS visual outputs and a CSV summary table for review.

Approximate Runtime

•	The tool currently takes approximately 35 minutes to complete, depending on route length, internet/service performance, and the number of APPEIT layer overlaps returned.

•	Because many inputs are web-based ArcGIS REST services, runtime can vary between runs.

How the Tool Works

The tool creates two route buffers and runs separate intersect analyses against the APPEIT datasets based on the assigned review group.

•	75-foot buffer - used for Primary review layers.

•	25-foot buffer - used for Secondary review layers.

Each APPEIT dataset is assigned to either the 75-foot Primary review group or the 25-foot Secondary review group. The tool intersects the appropriate buffer with each dataset and separates the results by source geometry type.

•	Point layers produce point conflict outputs.

•	Line layers produce line conflict outputs.

•	Polygon layers produce polygon conflict outputs.

For each conflict, the tool carries forward standardized reporting fields.

•	Category

•	Layer Name

•	Area Name

•	Buffer Ft

•	Primary/Secondary

•	Latitude

•	Longitude

The Area Name field is populated using the same general logic as APPEIT’s report output. Where APPEIT identifies a specific grouping field, that field is used to populate the area/resource name. Where no field is available, the value is listed as NA. For FEMA flood hazard data, the tool uses FLD\_ZONE so the flood zone value is shown.

GIS Outputs Generated

The tool creates six visual conflict layers. These layers show the actual spatial overlaps between the route buffer and the APPEIT datasets, separated by buffer distance and geometry type.

•	Conflict\_75\_Primary\_POINT

•	Conflict\_75\_Primary\_LINE

•	Conflict\_75\_Primary\_POLYGON

•	Conflict\_25\_Secondary\_POINT

•	Conflict\_25\_Secondary\_LINE

•	Conflict\_25\_Secondary\_POLYGON

75-Foot Primary Outputs

•	Conflict\_75\_Primary\_POINT - shows point-based APPEIT resources within the 75-foot route buffer.

•	Conflict\_75\_Primary\_LINE - shows line-based APPEIT resources intersecting the 75-foot route buffer.

•	Conflict\_75\_Primary\_POLYGON - shows polygon-based APPEIT resource areas overlapping the 75-foot route buffer.

25-Foot Secondary Outputs

•	Conflict\_25\_Secondary\_POINT - shows point-based APPEIT resources within the 25-foot route buffer.

•	Conflict\_25\_Secondary\_LINE - shows line-based APPEIT resources intersecting the 25-foot route buffer.

•	Conflict\_25\_Secondary\_POLYGON - shows polygon-based APPEIT resource areas overlapping the 25-foot route buffer.

Latitude/Longitude Output

The tool also creates a single point feature class called What\_Is\_The\_Lat\_Long. This layer contains one representative latitude/longitude point for every conflict record. Coordinates are calculated in WGS 1984.

•	Point conflicts use the point location.

•	Line conflicts use the midpoint of the line.

•	Polygon conflicts use the polygon centroid.

CSV Output

The tool exports a CSV summary table intended to support review, filtering, and reporting outside of ArcGIS Pro. The Buffer Ft and Primary Secondary fields allow the team to distinguish between 75-foot Primary results and 25-foot Secondary results.

•	Category

•	Layer Name

•	Area Name

•	Buffer Ft

•	Primary Secondary

•	Latitude

•	Longitude

Important Notes

•	The tool expects the APPEIT-related layers to be loaded in the active ArcGIS Pro map unless a map name override is provided.

•	The outputs are intended for preliminary screening and review support. Any identified overlap should still be interpreted in the context of the project scope, field conditions, and applicable agency requirements.

•	The CSV is a reporting aid; the GIS outputs should be used to visually confirm where overlaps occur along or near the proposed route.



