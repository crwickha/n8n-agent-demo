#!/usr/bin/env python3
"""
Cisco Meraki MCP Server - Fully Custom HTTP Implementation
No MCP SDK decorators - handles JSON-RPC directly
"""

import os
import json
import logging
from typing import Any, Dict, Optional

import meraki
from aiohttp import web

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Meraki dashboard client
dashboard = None
default_org_id = None


def initialize_meraki():
    """Initialize Meraki dashboard API"""
    global dashboard, default_org_id
    
    api_key = os.environ.get("MERAKI_API_KEY", "")
    org_id = os.environ.get("MERAKI_ORG_ID", "")
    
    if api_key:
        dashboard = meraki.DashboardAPI(api_key, suppress_logging=True)
        logger.info("Meraki API initialized successfully")
        
        if org_id:
            default_org_id = org_id
            logger.info(f"Default organization set: {org_id}")
        return True
    else:
        logger.error("MERAKI_API_KEY environment variable not set!")
        return False


# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

TOOLS = [
    {
        "name": "list_organizations",
        "description": "List all Meraki organizations",
        "inputSchema": {"type": "object", "properties": {}, "required": []}
    },
    {
        "name": "get_organization_summary",
        "description": "Get comprehensive organization overview including device counts, license info, and network summary",
        "inputSchema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Organization ID"}
            },
            "required": []
        }
    },
    {
        "name": "list_networks",
        "description": "List all networks in organization",
        "inputSchema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Organization ID"}
            },
            "required": []
        }
    },
    {
        "name": "create_network",
        "description": "Create a new network",
        "inputSchema": {
            "type": "object",
            "properties": {
                "org_id": {"type": "string", "description": "Organization ID"},
                "name": {"type": "string", "description": "Network name"},
                "product_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of product types: appliance, switch, wireless, camera, sensor, cellularGateway"
                },
                "tags": {"type": "array", "items": {"type": "string"}},
                "timezone": {"type": "string", "description": "Timezone (e.g., America/Los_Angeles)"},
                "notes": {"type": "string"}
            },
            "required": ["name", "product_types"]
        }
    },
    {
        "name": "update_network",
        "description": "Update network configuration",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "name": {"type": "string"},
                "timezone": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "notes": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "delete_network",
        "description": "Delete a network",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "list_devices",
        "description": "List all devices in a network",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "get_device_detail",
        "description": "Get comprehensive device information including status, clients, and performance",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string", "description": "Device serial number"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "update_device",
        "description": "Update device configuration",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "name": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "lat": {"type": "number", "description": "Latitude"},
                "lng": {"type": "number", "description": "Longitude"},
                "address": {"type": "string"},
                "notes": {"type": "string"},
                "move_map_marker": {"type": "boolean"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "reboot_device",
        "description": "Reboot a device",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "blink_device_leds",
        "description": "Blink device LEDs for identification",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "duration": {"type": "integer", "description": "Duration in seconds (default: 20)"},
                "duty": {"type": "integer", "description": "Duty cycle percentage (default: 50)"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "list_ssids",
        "description": "List all SSIDs in a network",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_ssid",
        "description": "Create or update SSID configuration",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "number": {"type": "integer", "description": "SSID number (0-14)"},
                "name": {"type": "string"},
                "enabled": {"type": "boolean"},
                "auth_mode": {"type": "string", "description": "open, psk, 8021x-radius"},
                "psk": {"type": "string", "description": "Pre-shared key for psk mode"},
                "encryption_mode": {"type": "string", "description": "wpa, wep, wpa-eap"},
                "ip_assignment_mode": {"type": "string", "description": "Bridge mode, NAT mode"},
                "use_vlan_tagging": {"type": "boolean"},
                "vlan_id": {"type": "integer"},
                "default_vlan_id": {"type": "integer"},
                "visible": {"type": "boolean"},
                "available_on_all_aps": {"type": "boolean"}
            },
            "required": ["network_id", "number"]
        }
    },
    {
        "name": "update_rf_profiles",
        "description": "Configure RF profiles for wireless optimization",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "rf_profile_id": {"type": "string"},
                "name": {"type": "string"},
                "band_selection_type": {"type": "string"},
                "client_balancing_enabled": {"type": "boolean"},
                "min_bitrate_type": {"type": "string"},
                "ap_band_settings": {"type": "object"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "list_switch_ports",
        "description": "List all ports on a switch",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "configure_switch_port",
        "description": "Configure individual switch port settings",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "port_id": {"type": "string"},
                "name": {"type": "string"},
                "enabled": {"type": "boolean"},
                "type": {"type": "string", "description": "access or trunk"},
                "vlan": {"type": "integer"},
                "voice_vlan": {"type": "integer"},
                "allowed_vlans": {"type": "string", "description": "all or comma-separated list"},
                "poe_enabled": {"type": "boolean"},
                "isolation_enabled": {"type": "boolean"},
                "rstp_enabled": {"type": "boolean"},
                "stp_guard": {"type": "string", "description": "disabled, root guard, bpdu guard, loop guard"},
                "access_policy_type": {"type": "string"},
                "link_negotiation": {"type": "string"},
                "port_schedule_id": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["serial", "port_id"]
        }
    },
    {
        "name": "configure_vlans",
        "description": "Configure VLANs for a network",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "vlan_id": {"type": "integer"},
                "name": {"type": "string"},
                "subnet": {"type": "string"},
                "appliance_ip": {"type": "string"},
                "group_policy_id": {"type": "string"},
                "dhcp_handling": {"type": "string"},
                "dhcp_lease_time": {"type": "string"},
                "dhcp_boot_options_enabled": {"type": "boolean"},
                "dhcp_options": {"type": "array", "items": {"type": "object"}},
                "reserved_ip_ranges": {"type": "array", "items": {"type": "object"}},
                "dns_nameservers": {"type": "string"}
            },
            "required": ["network_id", "vlan_id", "name"]
        }
    },
    {
        "name": "get_firewall_rules",
        "description": "Get Layer 3 or Layer 7 firewall rules",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "rule_type": {"type": "string", "description": "l3 or l7"}
            },
            "required": ["network_id", "rule_type"]
        }
    },
    {
        "name": "update_firewall_rules",
        "description": "Update firewall rules (L3 or L7)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "rule_type": {"type": "string", "description": "l3 or l7"},
                "rules": {"type": "array", "items": {"type": "object"}}
            },
            "required": ["network_id", "rule_type", "rules"]
        }
    },
    {
        "name": "configure_content_filtering",
        "description": "Configure content filtering and malware protection",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "allowed_url_patterns": {"type": "array", "items": {"type": "string"}},
                "blocked_url_patterns": {"type": "array", "items": {"type": "string"}},
                "blocked_url_categories": {"type": "array", "items": {"type": "string"}},
                "url_category_list_size": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_intrusion_detection",
        "description": "Configure intrusion detection and prevention",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "mode": {"type": "string", "description": "disabled, detection, prevention"},
                "ids_rulesets": {"type": "string", "description": "connectivity, balanced, security"},
                "protected_networks": {"type": "object"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "get_network_clients",
        "description": "List clients connected to network with details",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "timespan": {"type": "integer", "description": "Timespan in seconds (max: 2592000)"},
                "per_page": {"type": "integer"},
                "starting_after": {"type": "string"},
                "ending_before": {"type": "string"},
                "statuses": {"type": "array", "items": {"type": "string"}},
                "ip": {"type": "string"},
                "ip6": {"type": "string"},
                "mac": {"type": "string"},
                "os": {"type": "string"},
                "description": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "get_client_detail",
        "description": "Get detailed information about a specific client",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "client_id": {"type": "string", "description": "Client ID or MAC address"}
            },
            "required": ["network_id", "client_id"]
        }
    },
    {
        "name": "update_client_policy",
        "description": "Update client policy and group settings",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "client_id": {"type": "string"},
                "device_policy": {"type": "string", "description": "Allowed, Blocked, Normal"},
                "group_policy_id": {"type": "string"}
            },
            "required": ["network_id", "client_id"]
        }
    },
    {
        "name": "get_traffic_analysis",
        "description": "Get network traffic analysis and application usage",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "timespan": {"type": "integer"},
                "device_type": {"type": "string", "description": "wireless, switch, appliance"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_traffic_shaping",
        "description": "Configure traffic shaping rules and bandwidth limits",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "default_rules_enabled": {"type": "boolean"},
                "rules": {"type": "array", "items": {"type": "object"}}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "get_network_events",
        "description": "Get network events and logs",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "product_type": {"type": "string"},
                "included_event_types": {"type": "array", "items": {"type": "string"}},
                "excluded_event_types": {"type": "array", "items": {"type": "string"}},
                "device_mac": {"type": "string"},
                "device_serial": {"type": "string"},
                "device_name": {"type": "string"},
                "client_ip": {"type": "string"},
                "client_mac": {"type": "string"},
                "client_name": {"type": "string"},
                "per_page": {"type": "integer"},
                "starting_after": {"type": "string"},
                "ending_before": {"type": "string"}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_alerts",
        "description": "Configure network alert settings",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "default_destinations": {"type": "object"},
                "alerts": {"type": "array", "items": {"type": "object"}}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_site_to_site_vpn",
        "description": "Configure site-to-site VPN settings",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "mode": {"type": "string", "description": "none, spoke, hub"},
                "hubs": {"type": "array", "items": {"type": "object"}},
                "subnets": {"type": "array", "items": {"type": "object"}}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "configure_client_vpn",
        "description": "Configure client VPN settings",
        "inputSchema": {
            "type": "object",
            "properties": {
                "network_id": {"type": "string"},
                "enabled": {"type": "boolean"},
                "server_private_ip": {"type": "string"},
                "server_public_ip": {"type": "string"},
                "authentication_method": {"type": "string"},
                "dns_servers": {"type": "array", "items": {"type": "string"}},
                "client_address_pool": {"type": "string"},
                "shared_secret": {"type": "string"},
                "local_networks": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["network_id"]
        }
    },
    {
        "name": "run_ping_test",
        "description": "Run ping test from a device",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "target": {"type": "string", "description": "IP or hostname to ping"},
                "count": {"type": "integer", "description": "Number of packets"}
            },
            "required": ["serial", "target"]
        }
    },
    {
        "name": "run_cable_test",
        "description": "Run cable diagnostic test on switch port",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "ports": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["serial", "ports"]
        }
    },
    {
        "name": "get_packet_capture",
        "description": "Perform packet capture on device",
        "inputSchema": {
            "type": "object",
            "properties": {
                "serial": {"type": "string"},
                "duration": {"type": "integer", "description": "Duration in seconds"},
                "filters": {"type": "object"}
            },
            "required": ["serial"]
        }
    },
    {
        "name": "bulk_update_devices",
        "description": "Update multiple devices at once",
        "inputSchema": {
            "type": "object",
            "properties": {
                "updates": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "serial": {"type": "string"},
                            "name": {"type": "string"},
                            "tags": {"type": "array", "items": {"type": "string"}},
                            "notes": {"type": "string"}
                        }
                    }
                }
            },
            "required": ["updates"]
        }
    },
    {
        "name": "clone_network_settings",
        "description": "Clone settings from one network to another",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_network_id": {"type": "string"},
                "target_network_id": {"type": "string"},
                "settings_to_copy": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "vlans, firewall, ssids, alerts"
                }
            },
            "required": ["source_network_id", "target_network_id"]
        }
    }
]


# ============================================================================
# TOOL EXECUTION
# ============================================================================

def execute_tool(name: str, args: Dict[str, Any]) -> str:
    """Execute a tool and return JSON result"""
    if not dashboard:
        return json.dumps({"error": "Meraki API not initialized"})
    
    try:
        org_id = args.get("org_id", default_org_id)
        
        # Organization Management
        if name == "list_organizations":
            result = dashboard.organizations.getOrganizations()
            
        elif name == "get_organization_summary":
            if not org_id:
                return json.dumps({"error": "No organization ID provided"})
            result = {
                "organization": dashboard.organizations.getOrganization(org_id),
                "networks": dashboard.organizations.getOrganizationNetworks(org_id),
                "inventory": dashboard.organizations.getOrganizationInventoryDevices(org_id),
                "licenses": dashboard.organizations.getOrganizationLicenses(org_id),
                "admins": dashboard.organizations.getOrganizationAdmins(org_id)
            }
            
        # Network Management
        elif name == "list_networks":
            if not org_id:
                return json.dumps({"error": "No organization ID provided"})
            result = dashboard.organizations.getOrganizationNetworks(org_id)
            
        elif name == "create_network":
            if not org_id:
                return json.dumps({"error": "No organization ID provided"})
            network_data = {"name": args["name"], "productTypes": args["product_types"]}
            if "timezone" in args:
                network_data["timeZone"] = args["timezone"]
            if "tags" in args:
                network_data["tags"] = args["tags"]
            if "notes" in args:
                network_data["notes"] = args["notes"]
            result = dashboard.organizations.createOrganizationNetwork(org_id, **network_data)
            
        elif name == "update_network":
            update_data = {}
            if "name" in args:
                update_data["name"] = args["name"]
            if "timezone" in args:
                update_data["timeZone"] = args["timezone"]
            if "tags" in args:
                update_data["tags"] = args["tags"]
            if "notes" in args:
                update_data["notes"] = args["notes"]
            result = dashboard.networks.updateNetwork(args["network_id"], **update_data)
            
        elif name == "delete_network":
            dashboard.networks.deleteNetwork(args["network_id"])
            result = {"status": "Network deleted successfully"}
            
        # Device Management
        elif name == "list_devices":
            result = dashboard.networks.getNetworkDevices(args["network_id"])
            
        elif name == "get_device_detail":
            serial = args["serial"]
            result = {
                "device": dashboard.devices.getDevice(serial),
                "status": dashboard.devices.getDeviceStatus(serial),
                "clients": dashboard.devices.getDeviceClients(serial),
                "lldp_cdp": dashboard.devices.getDeviceLldpCdp(serial)
            }
            
        elif name == "update_device":
            serial = args["serial"]
            update_data = {}
            for field in ["name", "tags", "lat", "lng", "address", "notes"]:
                if field in args:
                    update_data[field] = args[field]
            if "move_map_marker" in args:
                update_data["moveMapMarker"] = args["move_map_marker"]
            result = dashboard.devices.updateDevice(serial, **update_data)
            
        elif name == "reboot_device":
            result = dashboard.devices.rebootDevice(args["serial"])
            
        elif name == "blink_device_leds":
            result = dashboard.devices.blinkDeviceLeds(
                args["serial"],
                duration=args.get("duration", 20),
                duty=args.get("duty", 50)
            )
            
        # Wireless Configuration
        elif name == "list_ssids":
            result = dashboard.wireless.getNetworkWirelessSsids(args["network_id"])
            
        elif name == "configure_ssid":
            ssid_config = {}
            field_map = [
                ("name", "name"), ("enabled", "enabled"), ("auth_mode", "authMode"),
                ("psk", "psk"), ("encryption_mode", "encryptionMode"),
                ("ip_assignment_mode", "ipAssignmentMode"), ("use_vlan_tagging", "useVlanTagging"),
                ("vlan_id", "vlanId"), ("default_vlan_id", "defaultVlanId"),
                ("visible", "visible"), ("available_on_all_aps", "availableOnAllAps")
            ]
            for snake, camel in field_map:
                if snake in args:
                    ssid_config[camel] = args[snake]
            result = dashboard.wireless.updateNetworkWirelessSsid(
                args["network_id"], args["number"], **ssid_config
            )
            
        elif name == "update_rf_profiles":
            rf_profile_id = args.get("rf_profile_id")
            if rf_profile_id:
                rf_config = {}
                field_map = [
                    ("name", "name"), ("band_selection_type", "bandSelectionType"),
                    ("client_balancing_enabled", "clientBalancingEnabled"),
                    ("min_bitrate_type", "minBitrateType"), ("ap_band_settings", "apBandSettings")
                ]
                for snake, camel in field_map:
                    if snake in args:
                        rf_config[camel] = args[snake]
                result = dashboard.wireless.updateNetworkWirelessRfProfile(
                    args["network_id"], rf_profile_id, **rf_config
                )
            else:
                result = dashboard.wireless.getNetworkWirelessRfProfiles(args["network_id"])
            
        # Switch Configuration
        elif name == "list_switch_ports":
            result = dashboard.switch.getDeviceSwitchPorts(args["serial"])
            
        elif name == "configure_switch_port":
            port_config = {}
            field_map = [
                ("name", "name"), ("enabled", "enabled"), ("type", "type"),
                ("vlan", "vlan"), ("voice_vlan", "voiceVlan"),
                ("allowed_vlans", "allowedVlans"), ("poe_enabled", "poeEnabled"),
                ("isolation_enabled", "isolationEnabled"), ("rstp_enabled", "rstpEnabled"),
                ("stp_guard", "stpGuard"), ("access_policy_type", "accessPolicyType"),
                ("link_negotiation", "linkNegotiation"), ("port_schedule_id", "portScheduleId"),
                ("tags", "tags")
            ]
            for snake, camel in field_map:
                if snake in args:
                    port_config[camel] = args[snake]
            result = dashboard.switch.updateDeviceSwitchPort(
                args["serial"], args["port_id"], **port_config
            )
            
        elif name == "configure_vlans":
            vlan_config = {"id": args["vlan_id"], "name": args["name"]}
            field_map = [
                ("subnet", "subnet"), ("appliance_ip", "applianceIp"),
                ("group_policy_id", "groupPolicyId"), ("dhcp_handling", "dhcpHandling"),
                ("dhcp_lease_time", "dhcpLeaseTime"), ("dhcp_boot_options_enabled", "dhcpBootOptionsEnabled"),
                ("dhcp_options", "dhcpOptions"), ("reserved_ip_ranges", "reservedIpRanges"),
                ("dns_nameservers", "dnsNameservers")
            ]
            for snake, camel in field_map:
                if snake in args:
                    vlan_config[camel] = args[snake]
            result = dashboard.appliance.createNetworkApplianceVlan(args["network_id"], **vlan_config)
            
        # Security & Firewall
        elif name == "get_firewall_rules":
            if args["rule_type"] == "l3":
                result = dashboard.appliance.getNetworkApplianceFirewallL3FirewallRules(args["network_id"])
            else:
                result = dashboard.appliance.getNetworkApplianceFirewallL7FirewallRules(args["network_id"])
                
        elif name == "update_firewall_rules":
            if args["rule_type"] == "l3":
                result = dashboard.appliance.updateNetworkApplianceFirewallL3FirewallRules(
                    args["network_id"], rules=args["rules"]
                )
            else:
                result = dashboard.appliance.updateNetworkApplianceFirewallL7FirewallRules(
                    args["network_id"], rules=args["rules"]
                )
                
        elif name == "configure_content_filtering":
            filter_config = {}
            if "allowed_url_patterns" in args:
                filter_config["allowedUrlPatterns"] = args["allowed_url_patterns"]
            if "blocked_url_patterns" in args:
                filter_config["blockedUrlPatterns"] = args["blocked_url_patterns"]
            if "blocked_url_categories" in args:
                filter_config["blockedUrlCategories"] = args["blocked_url_categories"]
            if "url_category_list_size" in args:
                filter_config["urlCategoryListSize"] = args["url_category_list_size"]
            result = dashboard.appliance.updateNetworkApplianceContentFiltering(
                args["network_id"], **filter_config
            )
            
        elif name == "configure_intrusion_detection":
            ids_config = {}
            if "mode" in args:
                ids_config["mode"] = args["mode"]
            if "ids_rulesets" in args:
                ids_config["idsRulesets"] = args["ids_rulesets"]
            if "protected_networks" in args:
                ids_config["protectedNetworks"] = args["protected_networks"]
            result = dashboard.appliance.updateNetworkApplianceSecurityIntrusion(
                args["network_id"], **ids_config
            )
            
        # Client Management
        elif name == "get_network_clients":
            client_params = {}
            field_map = [
                ("timespan", "timespan"), ("per_page", "perPage"),
                ("starting_after", "startingAfter"), ("ending_before", "endingBefore"),
                ("statuses", "statuses"), ("ip", "ip"), ("ip6", "ip6"),
                ("mac", "mac"), ("os", "os"), ("description", "description")
            ]
            for snake, camel in field_map:
                if snake in args:
                    client_params[camel] = args[snake]
            result = dashboard.networks.getNetworkClients(args["network_id"], **client_params)
            
        elif name == "get_client_detail":
            result = dashboard.networks.getNetworkClient(args["network_id"], args["client_id"])
            
        elif name == "update_client_policy":
            policy_config = {}
            if "device_policy" in args:
                policy_config["devicePolicy"] = args["device_policy"]
            if "group_policy_id" in args:
                policy_config["groupPolicyId"] = args["group_policy_id"]
            result = dashboard.networks.updateNetworkClientPolicy(
                args["network_id"], args["client_id"], **policy_config
            )
            
        # Traffic Analysis & QoS
        elif name == "get_traffic_analysis":
            result = dashboard.networks.getNetworkTraffic(
                args["network_id"],
                timespan=args.get("timespan", 7200),
                deviceType=args.get("device_type", "wireless")
            )
            
        elif name == "configure_traffic_shaping":
            shaping_config = {}
            if "default_rules_enabled" in args:
                shaping_config["defaultRulesEnabled"] = args["default_rules_enabled"]
            if "rules" in args:
                shaping_config["rules"] = args["rules"]
            result = dashboard.networks.updateNetworkTrafficShaping(args["network_id"], **shaping_config)
            
        # Monitoring & Alerts
        elif name == "get_network_events":
            event_params = {}
            field_map = [
                ("product_type", "productType"), ("included_event_types", "includedEventTypes"),
                ("excluded_event_types", "excludedEventTypes"), ("device_mac", "deviceMac"),
                ("device_serial", "deviceSerial"), ("device_name", "deviceName"),
                ("client_ip", "clientIp"), ("client_mac", "clientMac"),
                ("client_name", "clientName"), ("per_page", "perPage"),
                ("starting_after", "startingAfter"), ("ending_before", "endingBefore")
            ]
            for snake, camel in field_map:
                if snake in args:
                    event_params[camel] = args[snake]
            result = dashboard.networks.getNetworkEvents(args["network_id"], **event_params)
            
        elif name == "configure_alerts":
            alert_config = {}
            if "default_destinations" in args:
                alert_config["defaultDestinations"] = args["default_destinations"]
            if "alerts" in args:
                alert_config["alerts"] = args["alerts"]
            result = dashboard.networks.updateNetworkAlertsSettings(args["network_id"], **alert_config)
            
        # VPN Configuration
        elif name == "configure_site_to_site_vpn":
            vpn_config = {}
            if "mode" in args:
                vpn_config["mode"] = args["mode"]
            if "hubs" in args:
                vpn_config["hubs"] = args["hubs"]
            if "subnets" in args:
                vpn_config["subnets"] = args["subnets"]
            result = dashboard.appliance.updateNetworkApplianceVpnSiteToSiteVpn(
                args["network_id"], **vpn_config
            )
            
        elif name == "configure_client_vpn":
            vpn_config = {}
            field_map = [
                ("enabled", "enabled"), ("server_private_ip", "serverPrivateIp"),
                ("server_public_ip", "serverPublicIp"), ("authentication_method", "authenticationMethod"),
                ("dns_servers", "dnsServers"), ("client_address_pool", "clientAddressPool"),
                ("shared_secret", "sharedSecret"), ("local_networks", "localNetworks")
            ]
            for snake, camel in field_map:
                if snake in args:
                    vpn_config[camel] = args[snake]
            result = dashboard.appliance.updateNetworkApplianceClientVpnSettings(
                args["network_id"], **vpn_config
            )
            
        # Troubleshooting Tools
        elif name == "run_ping_test":
            result = dashboard.devices.createDeviceLiveToolsPingDevice(
                args["serial"], target=args["target"], count=args.get("count", 5)
            )
            
        elif name == "run_cable_test":
            result = dashboard.devices.createDeviceLiveToolsCableTest(
                args["serial"], ports=args["ports"]
            )
            
        elif name == "get_packet_capture":
            result = dashboard.devices.createDevicePacketCapture(
                args["serial"],
                duration=args.get("duration", 60),
                filters=args.get("filters", {})
            )
            
        # Bulk Operations
        elif name == "bulk_update_devices":
            results = []
            for update in args["updates"]:
                serial = update.pop("serial", None)
                if not serial:
                    results.append({"error": "Missing serial number"})
                    continue
                try:
                    updated = dashboard.devices.updateDevice(serial, **update)
                    results.append({"serial": serial, "status": "success", "device": updated})
                except Exception as e:
                    results.append({"serial": serial, "status": "failed", "error": str(e)})
            result = results
            
        elif name == "clone_network_settings":
            source_id = args["source_network_id"]
            target_id = args["target_network_id"]
            settings = args.get("settings_to_copy", ["vlans", "firewall", "ssids"])
            
            results = {}
            if "vlans" in settings:
                try:
                    vlans = dashboard.appliance.getNetworkApplianceVlans(source_id)
                    for vlan in vlans:
                        dashboard.appliance.createNetworkApplianceVlan(target_id, **vlan)
                    results["vlans"] = "success"
                except Exception as e:
                    results["vlans"] = f"failed: {str(e)}"
                    
            if "firewall" in settings:
                try:
                    l3_rules = dashboard.appliance.getNetworkApplianceFirewallL3FirewallRules(source_id)
                    dashboard.appliance.updateNetworkApplianceFirewallL3FirewallRules(
                        target_id, rules=l3_rules["rules"]
                    )
                    results["firewall"] = "success"
                except Exception as e:
                    results["firewall"] = f"failed: {str(e)}"
                    
            if "ssids" in settings:
                try:
                    ssids = dashboard.wireless.getNetworkWirelessSsids(source_id)
                    for i, ssid in enumerate(ssids):
                        if ssid.get("name"):
                            dashboard.wireless.updateNetworkWirelessSsid(target_id, i, **ssid)
                    results["ssids"] = "success"
                except Exception as e:
                    results["ssids"] = f"failed: {str(e)}"
                    
            if "alerts" in settings:
                try:
                    alerts = dashboard.networks.getNetworkAlertsSettings(source_id)
                    dashboard.networks.updateNetworkAlertsSettings(target_id, **alerts)
                    results["alerts"] = "success"
                except Exception as e:
                    results["alerts"] = f"failed: {str(e)}"
                    
            result = results
            
        else:
            return json.dumps({"error": f"Unknown tool: {name}"})
        
        return json.dumps(result, indent=2, default=str)
        
    except Exception as e:
        logger.error(f"Error executing tool {name}: {str(e)}")
        return json.dumps({"error": str(e)})


# ============================================================================
# HTTP HANDLERS
# ============================================================================

async def handle_mcp_request(request: web.Request) -> web.Response:
    """Handle MCP JSON-RPC requests"""
    try:
        body = await request.json()
        logger.info(f"Received: {body.get('method', 'unknown')}")
        
        method = body.get("method", "")
        params = body.get("params", {})
        request_id = body.get("id")
        
        # Handle different MCP methods
        if method == "initialize":
            response_data = {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False}
                },
                "serverInfo": {
                    "name": "meraki-mcp-server",
                    "version": "1.0.0"
                }
            }
        elif method == "tools/list":
            response_data = {"tools": TOOLS}
        elif method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments", {})
            
            # Filter out n8n-specific parameters that aren't part of the tool schema
            filtered_args = {
                k: v for k, v in tool_args.items()
                if k not in ["sessionId", "action", "chatInput", "toolCallId"]
            }
            
            result_text = execute_tool(tool_name, filtered_args)
            response_data = {
                "content": [{"type": "text", "text": result_text}]
            }
        elif method == "notifications/initialized":
            return web.Response(status=204)
        else:
            response_data = {"error": f"Unknown method: {method}"}
        
        response = {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": response_data
        }
        
        return web.json_response(response)
        
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return web.json_response({
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32603, "message": str(e)}
        }, status=500)


async def health_check(request: web.Request) -> web.Response:
    """Health check endpoint"""
    return web.json_response({
        "status": "healthy",
        "service": "meraki-mcp-server",
        "meraki_initialized": dashboard is not None
    })


def create_app() -> web.Application:
    """Create the aiohttp application"""
    app = web.Application()
    app.router.add_get("/health", health_check)
    app.router.add_post("/mcp", handle_mcp_request)
    return app


if __name__ == "__main__":
    initialize_meraki()
    app = create_app()
    logger.info("Starting Meraki MCP Server on port 3000")
    web.run_app(app, host="0.0.0.0", port=3000)
