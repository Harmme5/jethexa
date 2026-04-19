#!/usr/bin/env python3
import os
import sys
from common import load_user_config, normalize_dns_list, save_user_config, sync_sta_from_active_profile


def print_usage():
    print("Usage:")
    print("  hw_profile.py list")
    print("  hw_profile.py use <name>")
    print("  hw_profile.py add <name> <ssid> <password> [dns1,dns2,...]")
    print("  hw_profile.py remove <name>")


def load_profiles_config():
    conf = load_user_config()
    profiles = conf.get("profiles", {})
    if not isinstance(profiles, dict):
        profiles = {}
        conf["profiles"] = profiles
    return conf, profiles


def list_profiles():
    conf, profiles = load_profiles_config()
    active_profile = conf.get("active_profile", "")
    if not profiles:
        print("No WiFi profiles saved")
        return

    for name in sorted(profiles.keys()):
        profile = profiles.get(name, {})
        marker = "*" if name == active_profile else " "
        print("{} {} -> {}".format(marker, name, profile.get("ssid", "")))


def use_profile(name):
    conf, profiles = load_profiles_config()
    if name not in profiles:
        print("Profile not found: {}".format(name))
        return 1

    conf["active_profile"] = name
    conf["mode"] = "sta"
    conf = sync_sta_from_active_profile(conf)
    save_user_config(conf)
    os.system("systemctl restart hw_wifi.service")
    print("Switched to profile: {}".format(name))
    return 0


def add_profile(name, ssid, password, dns_arg=""):
    conf, profiles = load_profiles_config()
    conf = sync_sta_from_active_profile(conf)
    profile = {
        "ssid": ssid,
        "password": password,
        "timeout": conf.get("sta", {}).get("timeout", 30),
    }

    dns_list = normalize_dns_list(dns_arg.split(",") if dns_arg != "" else [])
    if dns_list:
        profile["dns"] = dns_list

    for key in ("akm_type", "cipher_type"):
        value = conf.get("sta", {}).get(key)
        if value is not None:
            profile[key] = value

    profiles[name] = profile
    conf["profiles"] = profiles
    save_user_config(conf)
    print("Saved profile: {}".format(name))
    return 0


def remove_profile(name):
    conf, profiles = load_profiles_config()
    if name not in profiles:
        print("Profile not found: {}".format(name))
        return 1

    del profiles[name]
    conf["profiles"] = profiles
    if conf.get("active_profile", "") == name:
        conf["active_profile"] = ""
    conf = sync_sta_from_active_profile(conf)
    save_user_config(conf)
    print("Removed profile: {}".format(name))
    return 0


def main(argv):
    if len(argv) < 2:
        print_usage()
        return 1

    command = argv[1]
    if command == "list":
        list_profiles()
        return 0
    if command == "use" and len(argv) == 3:
        return use_profile(argv[2])
    if command == "add" and len(argv) in (5, 6):
        result = add_profile(*argv[2:])
        if result == 0:
            return use_profile(argv[2])
        return result
    if command == "remove" and len(argv) == 3:
        return remove_profile(argv[2])

    print_usage()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
