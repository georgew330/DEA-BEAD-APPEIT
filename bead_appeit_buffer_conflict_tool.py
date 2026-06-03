# -*- coding: utf-8 -*-
"""
BEAD APPEIT-style Buffer Conflict Analysis Tool

ArcGIS Pro script-tool draft.

Suggested script tool parameters:
0 - Input Fiber Route Line Feature Class            Feature Layer / Feature Class
1 - Output Geodatabase                             Workspace
2 - Output CSV File                                File, optional
3 - APPEIT Map Name                                String, optional
4 - Add Outputs To Map                             Boolean, optional

What it creates:
- Conflict_75_Primary_POINT
- Conflict_75_Primary_LINE
- Conflict_75_Primary_POLYGON
- Conflict_25_Secondary_POINT
- Conflict_25_Secondary_LINE
- Conflict_25_Secondary_POLYGON
- What_Is_The_Lat_Long, including County
- CSV with Result ID, Category, Layer Name, Area Name, County, Latitude, Longitude

Notes:
- This expects the APPEIT layers to already be in ArcGIS Pro.
- It uses APPEIT's hosted index table to identify Category, Field, and ResourceArea.
- Area_Name uses the same APPEIT idea as GroupValue: if the index table says Field = COMMONNAME,
  Area_Name is calculated from COMMONNAME. If no Field is listed, Area_Name = NA.
- Polygon and line conflict outputs are converted from multipart to singlepart after intersect so separate
  physical overlap areas/segments are reported as separate conflict records.
"""

import arcpy
import os
import csv
import re
import datetime as dt
from arcgis.gis import GIS

arcpy.env.overwriteOutput = True

# ---------------------------------------------------------------------
# HARD-CODED DATASET CONFIG FROM THE BEAD CROSSWALK SPREADSHEET
# ---------------------------------------------------------------------
# buffer_ft 75 = Primary; buffer_ft 25 = Secondary.
# Source_URL is used to match the corresponding layer already loaded in ArcGIS Pro.

DATASETS = [{'buffer_ft': 75,
  'conflict_type': 'NPS_Land',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/NPS_Land_Permitting_Layer/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USBR_Land',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/USBR_Land_for_Permitting/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USACE_Lands',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/USACE_Land_Permitting_Layer/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'BIA_AIAN_National_LAR',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://biamaps.geoplatform.gov/server/rest/services/DivLTR/BIA_AIAN_National_LAR/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'BIA_AIAN_LAR_Supplemental',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://biamaps.geoplatform.gov/server/rest/services/DivLTR/BIA_AIAN_LAR_Supplemental/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'BIA_AIAN_Tribal_Statistical_Areas',
  'potential_requirement': 'Informational / Reference Only',
  'primary_secondary': 'Primary',
  'source_url': 'https://biamaps.geoplatform.gov/server/rest/services/DivLTR/BIA_AIAN_Tribal_Statistical_Areas/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Alaska_Native_Hawaiian_Areas',
  'potential_requirement': 'Informational / Reference Only',
  'primary_secondary': 'Secondary',
  'source_url': 'https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/AIANNHA/MapServer/47'},
 {'buffer_ft': 75,
  'conflict_type': 'DoD_Lands',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/DoD_Lands_for_Permitting/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USFS_Surface_Ownership',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_BasicOwnership_01/MapServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USFWS_Realty_Boundaries',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/QVENGdaPbd4LUkLV/ArcGIS/rest/services/FWSInterest_Simplified_Authoritative/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'BLM_Lands',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Bureau_of_Land_Management_Lands/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USACE_Land_Parcel_Area',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://geospatial.sec.usace.army.mil/server/rest/services/REMIS/cwldm/FeatureServer/4'},
 {'buffer_ft': 75,
  'conflict_type': 'Critical_Habitat_Final',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/USFWS_Critical_Habitat/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'Critical_Habitat_Proposed',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/QVENGdaPbd4LUkLV/arcgis/rest/services/USFWS_Critical_Habitat/FeatureServer/2'},
 {'buffer_ft': 25,
  'conflict_type': 'Impaired_Waters_Areas',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/ATTAINS_Assessment/FeatureServer/2'},
 {'buffer_ft': 25,
  'conflict_type': 'Sole_Source_Aquifers',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://geopub.epa.gov/arcgis/rest/services/NEPAssist/Water/MapServer/6'},
 {'buffer_ft': 25,
  'conflict_type': 'Ozone_2015',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/2'},
 {'buffer_ft': 25,
  'conflict_type': 'Ozone_2008',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/1'},
 {'buffer_ft': 25,
  'conflict_type': 'Ozone_1997',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'PM25_Annual_2012',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/7'},
 {'buffer_ft': 25,
  'conflict_type': 'PM25_24hr_2006',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/5'},
 {'buffer_ft': 25,
  'conflict_type': 'PM25_Annual_1997',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/6'},
 {'buffer_ft': 25,
  'conflict_type': 'PM10_1987',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/8'},
 {'buffer_ft': 25,
  'conflict_type': 'Lead_2008',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/3'},
 {'buffer_ft': 25,
  'conflict_type': 'SO2_2010',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/Nonattainment_Areas_and_Designations/FeatureServer/4'},
 {'buffer_ft': 25,
  'conflict_type': 'Electric_Retail_Territories',
  'potential_requirement': 'Informational / Reference Only',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/Electric_Retail_Service_Territories_HIFLD/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USFS_ROW',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_ALPStatusAndEncumbrance_01/MapServer/71'},
 {'buffer_ft': 25,
  'conflict_type': 'USGS_Coal_Fields',
  'potential_requirement': 'Informational / Reference Only',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Coal_Fields_view/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USFWS_Wetlands',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Wetlands/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USA_Flood_Hazard_Areas',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services5.arcgis.com/7weheFjxuNkGGiZi/arcgis/rest/services/USA_Flood_Hazard_Areas_view/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'CBRS_Units',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Secondary',
  'source_url': 'https://cbrsgis.wim.usgs.gov/arcgis/rest/services/CoastalBarrierResourcesSystem/MapServer/3'},
 {'buffer_ft': 25,
  'conflict_type': 'Coastal_Zone_Mgmt',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://coast.noaa.gov/arcgis/rest/services/Hosted/CoastalZoneManagementAct/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Coral_Reef_Habitat',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/Coral_Reef_Habitat_Combined/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Leveed_Areas',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Secondary',
  'source_url': 'https://geospatial.sec.usace.army.mil/dls/rest/services/NLD/Public/FeatureServer/16'},
 {'buffer_ft': 75,
  'conflict_type': 'NRHP_Polygons',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/NationalRegisterofHistoricPlaces_Polygon/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Ala_Kahakai_NHT',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Ala_Kahakai_National_Historic_Trail_Official_Corridor/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USACE_Project_Points',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Primary',
  'source_url': 'https://geospatial.sec.usace.army.mil/server/rest/services/CPN/Corps_Project_Notebook/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'GSA_Federal_Real_Property',
  'potential_requirement': 'Informational / Reference Only',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/GSA_Federal_Real_Property_FY24/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'RCRA',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/FRS_INTERESTS_RCRA/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NPDES',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_NPDES/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NPDES_Major',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_NPDES_MAJOR/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'TRI',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_TRI/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'Superfund_NPL',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_SEMS_NPL/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'ACRES',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_ACRES/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'AIR',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_AIR/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_Natural_Gas_Wells',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/Natural_Gas_Wells_Permitting/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_Underground_Gas_Storage',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/EIA___Underground_Natural_Gas_Storage/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'EIA_Power_Plants',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Power_Plants_in_the_US/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USFS_Comm_Sites',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Primary',
  'source_url': 'https://apps.fs.usda.gov/arcx/rest/services/EDW/EDW_SpecialUsesCommunicationsSites_01/MapServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Coal_Mines',
  'potential_requirement': 'Environmental Review / Documentation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Surface_and_Underground_Coal_Mines_in_the_US/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'Railroad_Crossings',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/4yjifSiIG17X0gW4/arcgis/rest/services/FRA_Crossing_Inventory_Form_71_Current/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NRHP_Points',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/nrhp_points_v1/FeatureServer/0'},
 {'buffer_ft': 25,
  'conflict_type': 'Impaired_Waters_Points',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/ATTAINS_Assessment/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'USACE_Waterway_Network',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services7.arcgis.com/n1YM8pTrFmm7L4hs/ArcGIS/rest/services/Waterway_Networks/FeatureServer/1'},
 {'buffer_ft': 25,
  'conflict_type': 'Impaired_Waters_Lines',
  'potential_requirement': 'Agency Coordination / Consultation',
  'primary_secondary': 'Secondary',
  'source_url': 'https://services3.arcgis.com/OYP7N6mAJJCyH6hd/arcgis/rest/services/ATTAINS_Assessment/FeatureServer/1'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_NatGas_Pipelines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Natural_Gas_Interstate_and_Intrastate_Pipelines_1/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_CrudeOil_Pipelines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Crude_Oil_Trunk_Pipelines_1/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_HGL_Pipelines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Hydrocarbon_Gas_Liquids_Pipelines_1/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'EIA_Petroleum_Pipelines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Petroleum_Products_Pipelines_1/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'Electric_Transmission_Lines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/US_Electric_Power_Transmission_Lines/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'National_Scenic_Byways',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/xOi1kZaI0eWDREZv/ArcGIS/rest/services/FHWA_ScenicByways_03122026_gdb/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'Rail_Lines',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/Transportation_v1/FeatureServer/9'},
 {'buffer_ft': 75,
  'conflict_type': 'Wild_Scenic_Rivers',
  'potential_requirement': 'Permit / Authorization Likely',
  'primary_secondary': 'Primary',
  'source_url': 'https://geopub.epa.gov/arcgis/rest/services/NEPAssist/Water/MapServer/9'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Butterfield_Overland',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/NTIR_OTHER_ButterfieldOverlandTrailSRS_ln/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_California',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/CALI_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Captain_John_Smith',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/CAJO_Captain_John_Smith_Chesapeake_NHT_Centerline_ln/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_El_Camino_Tierra_Adentro',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ELCA_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_El_Camino_Los_Tejas',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/ELTE_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Iditarod',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Iditarod_National_Historic_Trail_BLM_Official_Temp/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Juan_Bautista_Anza',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/JUBA_NHT_/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Lewis_and_Clark',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Lewis_and_Clark_National_Historic_Trail_Congressionally_Designated_Route/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Mormon_Pioneer',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/MOPI_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Nez_Perce',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/gGHDlz6USftL5Pau/arcgis/rest/services/R01_NezPerceNeeMePoo_NationalHistoricTrail_Centerline/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Old_Spanish',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/OLSP_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Oregon',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/OREG_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Overmountain_Victory',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Overmountain_Victory_National_Historic_Trail_Official_Temp/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Pony_Express',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/POEX_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Santa_Fe',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/SAFE_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Selma_Montgomery',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Selma_to_Montgomery_National_Historic_Trail_Official/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Star_Spangled_Banner',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/Sta_Spangled_Banner_National_Historic_Trail_Official_Centerline/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Trail_of_Tears',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services1.arcgis.com/fBc8EJBxQRMcHlei/ArcGIS/rest/services/TRTE_NHT/FeatureServer/0'},
 {'buffer_ft': 75,
  'conflict_type': 'NHT_Washington_Rochambeau',
  'potential_requirement': 'Cultural / Historic Review',
  'primary_secondary': 'Primary',
  'source_url': 'https://services.arcgis.com/hRUr1F8lE8Jq2uJo/arcgis/rest/services/Washington_Rochambeau_National_Historic_Trail_Route/FeatureServer/2'}]

APPEIT_INDEX_ITEM_ID = "3792465f1b134f168d7cd0aecbb12945"
DEFAULT_MAP_NAME = "ArcGIS Pro Permitting and Environmental Information Tool (APPEIT) Map"
WGS84 = arcpy.SpatialReference(4326)

# County enrichment settings.
# The URL may be provided as either the FeatureServer root or the specific layer endpoint.
COUNTY_BOUNDARIES_URL = "https://services.arcgis.com/P3ePLMYs2RVChkJx/arcgis/rest/services/USA_Counties_Generalized_Boundaries/FeatureServer"
COUNTY_NAME_FIELD = "NAME"
COUNTY_OUTPUT_FIELD = "County"

STANDARD_FIELDS = [
    ("Category", "TEXT", 255),
    ("Layer_Name", "TEXT", 255),
    ("Area_Name", "TEXT", 500),
    ("Latitude", "DOUBLE", None),
    ("Longitude", "DOUBLE", None),
    ("Buffer_Ft", "LONG", None),
    ("Primary_Secondary", "TEXT", 50),
    ("Source_URL", "TEXT", 1000),
    ("Source_Geometry", "TEXT", 50),
    ("Potential_Requirement", "TEXT", 255),
    ("ResourceArea", "TEXT", 255),
    ("GroupField", "TEXT", 255)
]

KEEP_FIELDS = set([
    "OBJECTID", "FID", "Shape", "Shape_Length", "Shape_Area", "Shape__Length", "Shape__Area", "ORIG_FID",
    "Result_ID", "Category", "Layer_Name", "Area_Name", "Latitude", "Longitude", "Buffer_Ft", "Primary_Secondary",
    "Source_URL", "Source_Geometry", "Potential_Requirement", "ResourceArea", "GroupField", COUNTY_OUTPUT_FIELD,
])

# ---------------------------------------------------------------------
# SCRIPT TOOL PARAMETERS
# ---------------------------------------------------------------------

fiber_route = arcpy.GetParameterAsText(0)
output_gdb = arcpy.GetParameterAsText(1)
csv_output = arcpy.GetParameterAsText(2)
appeit_map_name = arcpy.GetParameterAsText(3) or DEFAULT_MAP_NAME
add_outputs_to_map_raw = arcpy.GetParameterAsText(4)
add_outputs_to_map = str(add_outputs_to_map_raw).strip().lower() in ("true", "1", "yes", "y")

arcpy.env.addOutputsToMap = add_outputs_to_map

if not csv_output:
    timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_output = os.path.join(os.path.dirname(output_gdb), f"BEAD_Conflict_Report_{timestamp}.csv")


def log(message):
    arcpy.AddMessage(str(message))
    print(message)


def warn(message):
    arcpy.AddWarning(str(message))
    print(f"WARNING: {message}")


def fail(message):
    arcpy.AddError(str(message))
    raise RuntimeError(message)


def clean_name(value, max_len=55):
    value = str(value or "Output")
    value = re.sub(r"[^A-Za-z0-9_]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    if not value:
        value = "Output"
    if value[0].isdigit():
        value = "_" + value
    return value[:max_len]


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def service_token(url):
    """Return a loose service/layer token for URL matching."""
    if not url:
        return ""

    u = str(url).lower().rstrip("/")

    # Defensive cleanup in case a noisy string is ever passed in
    u = re.split(r"\s|cimpath", u)[0].rstrip("/")

    m = re.search(r"/services/(.*?)/(featureserver|mapserver)/(\d+)$", u)

    if m:
        svc_name = re.sub(r"_view$", "", m.group(1))
        return normalize(svc_name + m.group(3))

    return normalize(u)


def field_exists(fc, field_name):
    return field_name in [f.name for f in arcpy.ListFields(fc)]


def ensure_field(fc, field_name, field_type="TEXT", field_length=255):
    if field_exists(fc, field_name):
        return
    if field_type.upper() == "TEXT":
        arcpy.management.AddField(fc, field_name, field_type, field_length=field_length)
    else:
        arcpy.management.AddField(fc, field_name, field_type)

def resolve_field_conflicts(fc):
    """
    If the intersect output already has fields that clash with our standard
    field names, rename them first so AddField doesn't choke and so our
    standard fields are clean and empty.
    """
    standard_names = {f[0].lower() for f in STANDARD_FIELDS}
    existing = arcpy.ListFields(fc)
    
    for f in existing:
        if f.required:
            continue
        if f.name.lower() in standard_names:
            new_name = f.name + "_src"
            try:
                arcpy.management.AlterField(fc, f.name, new_name, new_name)
                arcpy.AddMessage(f"  Renamed conflicting field {f.name} -> {new_name}")
            except Exception as ex:
                arcpy.AddWarning(f"  Could not rename conflicting field {f.name}: {ex}")

def add_standard_fields(fc):
    for field_name, field_type, field_length in STANDARD_FIELDS:
        ensure_field(fc, field_name, field_type, field_length or 255)


def resolve_field_name(fc, requested_field):
    """Find a field in fc by exact name, case-insensitive name, or alias."""
    if not requested_field or str(requested_field).strip().lower() in ("none", "na", "null"):
        return None
    requested = str(requested_field).strip()
    fields = arcpy.ListFields(fc)

    for f in fields:
        if f.name == requested:
            return f.name
    for f in fields:
        if f.name.lower() == requested.lower():
            return f.name
    for f in fields:
        if getattr(f, "aliasName", "") and f.aliasName.lower() == requested.lower():
            return f.name

    # Sometimes ArcGIS renames duplicate fields during Intersect. Try partial matching last.
    req_norm = normalize(requested)
    for f in fields:
        if normalize(f.name).endswith(req_norm) or normalize(f.name) == req_norm:
            return f.name
    return None


def keep_standard_fields_only(fc):
    delete_fields = []
    for field in arcpy.ListFields(fc):
        if field.required:
            continue
        if field.name not in KEEP_FIELDS:
            delete_fields.append(field.name)
    if delete_fields:
        arcpy.management.DeleteField(fc, delete_fields)


def get_layer_datasource_text(layer):
    """Return the dataSource string only. connectionProperties can contain noisy CIM text."""
    try:
        v = getattr(layer, "dataSource", None)
        if v:
            return str(v)
    except Exception:
        pass

    return ""


def get_project_layers(map_name):
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    maps = aprx.listMaps(map_name)

    if not maps:
        warn(f"Map named '{map_name}' not found. Searching all maps in the project instead.")
        maps = aprx.listMaps()

    def collect_feature_layers(container):
        layers = []

        for lyr in container.listLayers():
            try:
                if lyr.isFeatureLayer:
                    layers.append(lyr)

                if lyr.isGroupLayer:
                    layers.extend(collect_feature_layers(lyr))

            except Exception:
                continue

        return layers

    layers = []

    for m in maps:
        layers.extend(collect_feature_layers(m))

    return layers


def build_layer_lookup(layers):
    """Build several lookup indexes so matching can survive slightly different layer names/URLs."""
    by_norm_name = {}
    by_service_token = {}

    for lyr in layers:
        # 1. Store regular layer name
        try:
            by_norm_name.setdefault(normalize(lyr.name), lyr)
        except Exception:
            pass

        # 2. Store longName, which matters when layer is inside a group
        try:
            by_norm_name.setdefault(normalize(lyr.longName), lyr)

            # Also store only the final layer name from the longName
            # Example: Floodplains/Wetands\USA_Flood_Hazard_Areas -> USA_Flood_Hazard_Areas
            short_name = lyr.longName.split("\\")[-1]
            by_norm_name.setdefault(normalize(short_name), lyr)
        except Exception:
            pass

        # 3. Store source/service token
        ds_text = get_layer_datasource_text(lyr)
        token = service_token(ds_text)

        if token:
            by_service_token.setdefault(token, lyr)

    return by_norm_name, by_service_token


def find_layer_for_dataset(dataset, layers, by_norm_name, by_service_token):
    # 1. Best case: URL/service token match.
    wanted_token = service_token(dataset.get("source_url"))
    if wanted_token:
        for token, lyr in by_service_token.items():
            if wanted_token in token or token in wanted_token:
                return lyr

    # 2. Name match against conflict_type.
    name_key = normalize(dataset.get("conflict_type"))
    arcpy.AddMessage(f"Trying to match dataset name: {dataset.get('conflict_type')} -> normalized as: {name_key}")

    if name_key in by_norm_name:
        return by_norm_name[name_key]

    # 3. Loose name contains match.
    # Avoid false positives for short acronyms like TRI matching "Tribal".
    if name_key and len(name_key) >= 6:
        for lyr in layers:
            n = normalize(lyr.name)
            if name_key in n or n in name_key:
                return lyr

    # 4. Loose URL substring match against layer datasource text.
    src_norm = normalize(dataset.get("source_url"))
    for lyr in layers:
        ds_norm = normalize(get_layer_datasource_text(lyr))
        if src_norm and (src_norm in ds_norm or wanted_token in ds_norm):
            return lyr

        # Special fallback for USA Flood Hazard Areas
    # This uses the FeatureServer layer directly if the map lookup fails.
    if name_key == normalize("USA_Flood_Hazard_Areas"):
        flood_url = "https://services5.arcgis.com/7weheFjxuNkGGiZi/arcgis/rest/services/USA_Flood_Hazard_Areas_view/FeatureServer/0"

        try:
            arcpy.AddWarning("Map lookup failed for USA_Flood_Hazard_Areas. Using FeatureServer URL fallback.")
            flood_layer = arcpy.management.MakeFeatureLayer(
                flood_url,
                "USA_Flood_Hazard_Areas"
            ).getOutput(0)

            return flood_layer

        except Exception as ex:
            arcpy.AddWarning(f"FeatureServer fallback also failed for USA_Flood_Hazard_Areas: {ex}")

    return None


def get_appeit_index_rows():
    """
    Load the custom DEA APPEIT index CSV from ArcGIS Online.
    This replaces the official APPEIT index table.
    """
    try:
        import os
        import csv
        import tempfile
        from arcgis.gis import GIS

        gis = GIS("pro")
        item = gis.content.get(APPEIT_INDEX_ITEM_ID)

        if item is None:
            fail("Could not access custom DEA APPEIT index CSV item. Check ArcGIS Pro sign-in/network.")

        arcpy.AddMessage(f"Loaded custom DEA APPEIT index item: {item.title}")

        temp_dir = tempfile.mkdtemp()
        downloaded_path = item.download(save_path=temp_dir)

        if downloaded_path is None or not os.path.exists(downloaded_path):
            fail("Could not download custom DEA APPEIT index CSV item.")

        rows = []

        with open(downloaded_path, mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)

            for row in reader:
                rows.append(row)

        arcpy.AddMessage(f"Custom APPEIT index rows loaded: {len(rows)}")

        return rows

    except Exception as ex:
        fail(f"Could not load custom DEA APPEIT index CSV: {ex}")


def sql_escape(value):
    return str(value).replace("'", "''")


def get_index_info(index_table, layer_name, fallback_dataset):
    """Read APPEIT Category, Field, and ResourceArea for a layer from the custom CSV index."""
    info = {
        "category": fallback_dataset.get("potential_requirement") or "NA",
        "layer_name": layer_name,
        "group_field": None,
        "resource_area": "NA",
    }

    try:
        matches = []

        for attrs in index_table:
            csv_layer_name = attrs.get("Layer")

            if normalize(csv_layer_name) == normalize(layer_name):
                matches.append(attrs)

        if len(matches) == 1:
            attrs = matches[0]

            info["category"] = attrs.get("Category") or info["category"]
            info["layer_name"] = attrs.get("Layer") or layer_name
            info["group_field"] = attrs.get("Field") or None
            info["resource_area"] = attrs.get("ResourceArea") or "NA"

        elif len(matches) == 0:
            warn(f"No APPEIT index-table match for layer '{layer_name}'. Using fallback values.")

        else:
            warn(f"Multiple APPEIT index-table matches for layer '{layer_name}'. Using first match.")
            attrs = matches[0]

            info["category"] = attrs.get("Category") or info["category"]
            info["layer_name"] = attrs.get("Layer") or layer_name
            info["group_field"] = attrs.get("Field") or None
            info["resource_area"] = attrs.get("ResourceArea") or "NA"

    except Exception as ex:
        warn(f"Could not read APPEIT index info for '{layer_name}': {ex}")

    return info


def calculate_standard_values(fc, dataset, layer, source_geometry, index_info):
    """Populate the standard output fields, including Area_Name using APPEIT's Field -> GroupValue logic."""
    add_standard_fields(fc)

    group_field = index_info.get("group_field")
    resolved_group_field = resolve_field_name(fc, group_field)

    cursor_fields = [
        "Category", "Layer_Name", "Area_Name", "Buffer_Ft", "Primary_Secondary",
        "Source_URL", "Source_Geometry", "Potential_Requirement", "ResourceArea", "GroupField",
    ]
    if resolved_group_field:
        cursor_fields.append(resolved_group_field)

    with arcpy.da.UpdateCursor(fc, cursor_fields) as cursor:
        for row in cursor:
            area_value = "NA"
            if resolved_group_field:
                value = row[-1]
                if value not in (None, ""):
                    area_value = str(value)

            row[0] = index_info.get("category") or "NA"
            row[1] = index_info.get("layer_name") or layer.name
            row[2] = area_value
            row[3] = int(dataset.get("buffer_ft"))
            row[4] = dataset.get("primary_secondary") or ("Secondary" if int(dataset.get("buffer_ft")) == 25 else "Primary")
            row[5] = dataset.get("source_url") or ""
            row[6] = source_geometry
            row[7] = dataset.get("potential_requirement") or ""
            row[8] = index_info.get("resource_area") or "NA"
            row[9] = str(group_field) if group_field else "NA"
            cursor.updateRow(row)


def calc_lat_long_for_feature_class(fc):
    """Populate Latitude/Longitude in WGS84. Point=point, Polyline=midpoint, Polygon=centroid."""
    add_standard_fields(fc)
    shape_type = arcpy.Describe(fc).shapeType

    with arcpy.da.UpdateCursor(fc, ["SHAPE@", "Latitude", "Longitude"]) as cursor:
        for geom, lat, lon in cursor:
            if geom is None:
                continue
            geom_wgs = geom.projectAs(WGS84)
            if shape_type in ("Point", "Multipoint"):
                pnt = geom_wgs.centroid
            elif shape_type == "Polyline":
                pnt = geom_wgs.positionAlongLine(0.5, True).firstPoint
            elif shape_type == "Polygon":
                pnt = geom_wgs.centroid
            else:
                continue
            cursor.updateRow([geom, pnt.Y, pnt.X])


def make_buffer(fiber_fc, output_gdb, feet):
    out_fc = os.path.join(output_gdb, f"Route_Buffer_{feet}ft")
    if arcpy.Exists(out_fc):
        arcpy.management.Delete(out_fc)
    log(f"Creating {feet} ft route buffer...")
    arcpy.analysis.PairwiseBuffer(fiber_fc, out_fc, f"{feet} Feet", "ALL", None, "GEODESIC")
    return out_fc


def geometry_bucket(shape_type):
    """Return output bucket label and valid PairwiseIntersect output_type.

    ArcGIS PairwiseIntersect only accepts INPUT, LINE, or POINT for output_type.
    For polygon layers, use INPUT so buffer polygon + source polygon returns polygon overlap.
    Treat Multipoint as point-like so layers such as Impaired Waters - Assessment Points are not skipped.
    """
    if shape_type in ("Point", "Multipoint"):
        return "POINT", "POINT"
    if shape_type == "Polyline":
        return "LINE", "LINE"
    if shape_type == "Polygon":
        return "POLYGON", "INPUT"
    return None, None


def create_lat_long_point_fc(workspace, name="What_Is_The_Lat_Long"):
    out_fc = os.path.join(workspace, name)
    if arcpy.Exists(out_fc):
        arcpy.management.Delete(out_fc)
    arcpy.management.CreateFeatureclass(workspace, name, "POINT", spatial_reference=WGS84)
    ensure_field(out_fc, "Result_ID", "LONG")
    add_standard_fields(out_fc)
    return out_fc


def feature_to_wgs84_point(geom, shape_type):
    if geom is None:
        return None
    geom_wgs = geom.projectAs(WGS84)
    if shape_type in ("Point", "Multipoint"):
        return geom_wgs.centroid
    if shape_type == "Polyline":
        return geom_wgs.positionAlongLine(0.5, True).firstPoint
    if shape_type == "Polygon":
        return geom_wgs.centroid
    return None


def append_to_latlong_points(source_fc, latlong_fc):
    source_shape_type = arcpy.Describe(source_fc).shapeType
    fields = [
        "SHAPE@", "Category", "Layer_Name", "Area_Name", "Latitude", "Longitude", "Buffer_Ft", "Primary_Secondary",
        "Source_URL", "Source_Geometry", "Potential_Requirement", "ResourceArea", "GroupField"
    ]
    insert_fields = fields[:]

    with arcpy.da.SearchCursor(source_fc, fields) as search, arcpy.da.InsertCursor(latlong_fc, insert_fields) as insert:
        for row in search:
            pnt = feature_to_wgs84_point(row[0], source_shape_type)
            if pnt is None:
                continue
            point_geom = arcpy.PointGeometry(pnt, WGS84)
            new_row = list(row)
            new_row[0] = point_geom
            new_row[4] = pnt.Y
            new_row[5] = pnt.X
            insert.insertRow(new_row)


def assign_result_ids(latlong_fc):
    """Assign a simple 1-based Result_ID to each Where Is X,Y record."""
    ensure_field(latlong_fc, "Result_ID", "LONG")

    result_id = 1
    with arcpy.da.UpdateCursor(latlong_fc, ["Result_ID"]) as cursor:
        for row in cursor:
            row[0] = result_id
            cursor.updateRow(row)
            result_id += 1


def county_layer_url(county_url):
    """Return a specific FeatureServer/MapServer layer URL from either a root service URL or layer URL."""
    url = str(county_url or "").strip().rstrip("/")
    if not url:
        return url

    # If the URL already ends with a numeric layer id, use it as-is.
    if re.search(r"/(FeatureServer|MapServer)/\d+$", url, flags=re.IGNORECASE):
        return url

    # If the URL is the service root, default to layer 0.
    if re.search(r"/(FeatureServer|MapServer)$", url, flags=re.IGNORECASE):
        return url + "/0"

    return url


def add_county_to_latlong_points(latlong_fc, output_gdb, county_url, county_name_field):
    """
    Create final What_Is_The_Lat_Long output by spatially joining each lat/long
    point to the county polygon it intersects.

    The field mapping keeps all existing lat/long fields and adds only one
    county attribute field named County.
    """
    final_fc = os.path.join(output_gdb, "What_Is_The_Lat_Long")
    if arcpy.Exists(final_fc):
        arcpy.management.Delete(final_fc)

    county_layer_name = "County_Boundaries_For_LatLong_Join"
    county_layer = None

    try:
        layer_url = county_layer_url(county_url)
        log(f"Loading county boundaries: {layer_url}")
        county_layer = arcpy.management.MakeFeatureLayer(layer_url, county_layer_name).getOutput(0)

        resolved_county_field = resolve_field_name(county_layer, county_name_field)
        if not resolved_county_field:
            raise RuntimeError(
                f"County name field '{county_name_field}' was not found in the county boundary layer."
            )

        field_mappings = arcpy.FieldMappings()
        field_mappings.addTable(latlong_fc)

        county_field_map = arcpy.FieldMap()
        county_field_map.addInputField(county_layer, resolved_county_field)

        out_field = county_field_map.outputField
        out_field.name = COUNTY_OUTPUT_FIELD
        out_field.aliasName = COUNTY_OUTPUT_FIELD
        out_field.length = 255
        county_field_map.outputField = out_field

        field_mappings.addFieldMap(county_field_map)

        arcpy.analysis.SpatialJoin(
            target_features=latlong_fc,
            join_features=county_layer,
            out_feature_class=final_fc,
            join_operation="JOIN_ONE_TO_ONE",
            join_type="KEEP_ALL",
            field_mapping=field_mappings,
            match_option="INTERSECT"
        )

        # Spatial Join may add system fields such as Join_Count/TARGET_FID.
        keep_standard_fields_only(final_fc)

        # If the county service contains blank values or a point falls outside a county,
        # keep the row and mark the county as Unknown rather than dropping the result.
        with arcpy.da.UpdateCursor(final_fc, [COUNTY_OUTPUT_FIELD]) as cursor:
            for row in cursor:
                if row[0] in (None, ""):
                    row[0] = "Unknown"
                    cursor.updateRow(row)

        return final_fc

    except Exception as ex:
        warn(f"County enrichment failed. Keeping lat/long output without county values: {ex}")

        arcpy.management.CopyFeatures(latlong_fc, final_fc)
        ensure_field(final_fc, COUNTY_OUTPUT_FIELD, "TEXT", 255)

        with arcpy.da.UpdateCursor(final_fc, [COUNTY_OUTPUT_FIELD]) as cursor:
            for row in cursor:
                row[0] = "Unknown"
                cursor.updateRow(row)

        keep_standard_fields_only(final_fc)
        return final_fc

    finally:
        try:
            if county_layer is not None:
                arcpy.management.Delete(county_layer)
        except Exception:
            pass


def export_csv(latlong_fc, csv_path):
    folder = os.path.dirname(csv_path)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        writer.writerow([
            "Result ID",
            "Category",
            "Layer Name",
            "Area Name",
            "Buffer Ft",
            "Primary Secondary",
            "County",
            "Latitude",
            "Longitude"
        ])

        with arcpy.da.SearchCursor(
            latlong_fc,
            [
                "Result_ID",
                "Category",
                "Layer_Name",
                "Area_Name",
                "Buffer_Ft",
                "Primary_Secondary",
                COUNTY_OUTPUT_FIELD,
                "Latitude",
                "Longitude"
            ]
        ) as cursor:
            for row in cursor:
                writer.writerow(row)


def add_outputs_to_current_map(output_paths):
    if not add_outputs_to_map:
        return
    try:
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        m = aprx.activeMap
        if m:
            for path in output_paths:
                if path and arcpy.Exists(path):
                    m.addDataFromPath(path)
    except Exception as ex:
        warn(f"Could not add outputs to active map: {ex}")


# ---------------------------------------------------------------------
# VALIDATION
# ---------------------------------------------------------------------

if not fiber_route or not arcpy.Exists(fiber_route):
    fail("Input Fiber Route Line Feature Class does not exist or was not provided.")

if arcpy.Describe(fiber_route).shapeType != "Polyline":
    fail("Input Fiber Route must be a line/polyline feature class.")

if not output_gdb or not arcpy.Exists(output_gdb):
    fail("Output Geodatabase does not exist or was not provided.")

scratch_gdb = arcpy.env.scratchGDB or output_gdb

# ---------------------------------------------------------------------
# RUN TOOL
# ---------------------------------------------------------------------

log("=== Starting BEAD APPEIT-style Buffer Conflict Analysis ===")
log(f"Output GDB: {output_gdb}")
log(f"CSV Output: {csv_output}")

index_table = get_appeit_index_rows()
layers = get_project_layers(appeit_map_name)
if not layers:
    fail("No feature layers found in the APPEIT map or project.")

by_norm_name, by_service_token = build_layer_lookup(layers)

buffers = {
    75: make_buffer(fiber_route, output_gdb, 75),
    25: make_buffer(fiber_route, output_gdb, 25),
}

# Storage for temporary outputs by final output name.
temps_by_output = {
    "Conflict_75_Primary_POINT": [],
    "Conflict_75_Primary_LINE": [],
    "Conflict_75_Primary_POLYGON": [],
    "Conflict_25_Secondary_POINT": [],
    "Conflict_25_Secondary_LINE": [],
    "Conflict_25_Secondary_POLYGON": [],
}

processed = 0
conflict_layers = 0
empty = 0
failed = 0
missing = 0

for i, dataset in enumerate(DATASETS, start=1):
    conflict_type = dataset["conflict_type"]
    buffer_ft = int(dataset["buffer_ft"])
    primary_secondary = dataset.get("primary_secondary") or ("Secondary" if buffer_ft == 25 else "Primary")
    prefix = f"{buffer_ft}_{primary_secondary}"

    lyr = find_layer_for_dataset(dataset, layers, by_norm_name, by_service_token)
    if lyr is None:
        missing += 1
        warn(f"[MISSING] Could not find layer in ArcGIS Pro for {conflict_type}")
        continue

    processed += 1

    try:
        desc = arcpy.Describe(lyr)
        source_shape = desc.shapeType
        source_geom_label, output_type = geometry_bucket(source_shape)
        if not output_type:
            warn(f"[SKIP] Unsupported geometry {source_shape} for {lyr.name}")
            continue

        final_name = f"Conflict_{prefix}_{source_geom_label}"
        temp_name = clean_name(f"tmp_{prefix}_{source_geom_label}_{conflict_type}", 63)
        temp_fc = os.path.join(scratch_gdb, temp_name)
        if arcpy.Exists(temp_fc):
            arcpy.management.Delete(temp_fc)

        log(f"... {prefix} | {source_geom_label} | {lyr.name}")

        arcpy.analysis.PairwiseIntersect(
            [buffers[buffer_ft], lyr],
            temp_fc,
            output_type=output_type
        )

        cnt = int(arcpy.management.GetCount(temp_fc)[0])
        if cnt == 0:
            arcpy.management.Delete(temp_fc)
            empty += 1
            log(f"    [EMPTY] {lyr.name}")
            continue

        # For polygon and line datasets, a long route buffer can intersect one large/long
        # source feature in several disconnected places. PairwiseIntersect may preserve those
        # disconnected overlap pieces as one multipart feature. Split polygon and line results
        # to singlepart so each separate physical overlap area/segment becomes its own output
        # record, lat/long point, and CSV row. Leave point results unchanged.
        if source_geom_label in ("POLYGON", "LINE"):
            singlepart_name = clean_name(f"sp_{prefix}_{source_geom_label}_{conflict_type}", 63)
            singlepart_fc = os.path.join(scratch_gdb, singlepart_name)

            if arcpy.Exists(singlepart_fc):
                arcpy.management.Delete(singlepart_fc)

            if source_geom_label == "POLYGON":
                log("    Splitting multipart polygon overlaps into singlepart features...")
            else:
                log("    Splitting multipart line overlaps into singlepart features...")

            arcpy.management.MultipartToSinglepart(temp_fc, singlepart_fc)

            arcpy.management.Delete(temp_fc)
            temp_fc = singlepart_fc

            cnt = int(arcpy.management.GetCount(temp_fc)[0])
            if cnt == 0:
                arcpy.management.Delete(temp_fc)
                empty += 1
                log(f"    [EMPTY AFTER SINGLEPART] {lyr.name}")
                continue

            if source_geom_label == "POLYGON":
                log(f"    [SINGLEPART] {cnt} polygon overlap feature(s)")
            else:
                log(f"    [SINGLEPART] {cnt} line overlap segment(s)")

        resolve_field_conflicts(temp_fc)
        index_info = get_index_info(index_table, lyr.name, dataset)
        calculate_standard_values(temp_fc, dataset, lyr, source_geom_label, index_info)
        calc_lat_long_for_feature_class(temp_fc)
        keep_standard_fields_only(temp_fc)

        temps_by_output[final_name].append(temp_fc)
        conflict_layers += 1
        log(f"    [OK] {cnt} features")

    except Exception as ex:
        failed += 1
        warn(f"[FAILED] {conflict_type} / {getattr(lyr, 'name', 'unknown')} — {ex}")
        try:
            if 'temp_fc' in locals() and arcpy.Exists(temp_fc):
                arcpy.management.Delete(temp_fc)
        except Exception:
            pass

# Merge final visual outputs.
log("\n=== Creating Final Visual Outputs ===")
final_outputs = []
for final_name, temp_list in temps_by_output.items():
    final_fc = os.path.join(output_gdb, final_name)
    if arcpy.Exists(final_fc):
        arcpy.management.Delete(final_fc)

    if temp_list:
        arcpy.management.Merge(temp_list, final_fc)
        final_outputs.append(final_fc)
        log(f"[OK] Created {final_name} from {len(temp_list)} layer result(s)")
    else:
        log(f"[NO RESULTS] {final_name}")

# Create raw lat/long point layer from the six visual outputs.
# County enrichment is applied as a final isolated step so the core conflict logic stays unchanged.
log("\n=== Creating What_Is_The_Lat_Long ===")
raw_latlong_fc = create_lat_long_point_fc(scratch_gdb, "tmp_What_Is_The_Lat_Long_Raw")
for fc in final_outputs:
    append_to_latlong_points(fc, raw_latlong_fc)
latlong_count = int(arcpy.management.GetCount(raw_latlong_fc)[0])
assign_result_ids(raw_latlong_fc)
log(f"[OK] Raw What_Is_The_Lat_Long records: {latlong_count}")

log("\n=== Adding County Names To What_Is_The_Lat_Long ===")
latlong_fc = add_county_to_latlong_points(
    raw_latlong_fc,
    output_gdb,
    COUNTY_BOUNDARIES_URL,
    COUNTY_NAME_FIELD
)
log(f"[OK] County-enriched What_Is_The_Lat_Long created: {latlong_fc}")

# Export CSV from the same county-enriched point output.
log("\n=== Exporting CSV ===")
export_csv(latlong_fc, csv_output)
log(f"[OK] CSV created: {csv_output}")

# Cleanup temp outputs.
log("\n=== Cleaning Temporary Outputs ===")
for temp_list in temps_by_output.values():
    for temp_fc in temp_list:
        try:
            if arcpy.Exists(temp_fc):
                arcpy.management.Delete(temp_fc)
        except Exception:
            pass

try:
    if 'raw_latlong_fc' in locals() and arcpy.Exists(raw_latlong_fc):
        arcpy.management.Delete(raw_latlong_fc)
except Exception:
    pass

log("[OK] Temporary outputs cleaned")

add_outputs_to_current_map(final_outputs + [latlong_fc])

log("\n=== FINAL SUMMARY ===")
log(f"Datasets matched/processed: {processed}")
log(f"Dataset layers with conflicts: {conflict_layers}")
log(f"Empty layer results: {empty}")
log(f"Missing layers: {missing}")
log(f"Failed layers: {failed}")
log("\nFinal outputs:")
for fc in final_outputs:
    log(f"  {fc}")
log(f"  {latlong_fc}")
log(f"  {csv_output}")
log("\nDone.")
