#!/usr/bin/env python3
import copy
import os
import sys
import yaml

LOCAL_CONFIG_PATH = os.path.join(sys.path[0], "../config/hw_wifi.yaml")
USER_CONFIG_DIR = "/etc/Hiwonder"
USER_CONFIG_PATH = os.path.join(USER_CONFIG_DIR, "hw_wifi.yaml")


class Configure:
    def __init__(self, data):
        for k, v in data.items():
            if isinstance(v, dict):
                setattr(self, k, Configure(v))
            elif isinstance(v, (tuple, list)):
                setattr(self, k, [Configure(i) if isinstance(i, dict) else i for i in v])
            else:
                setattr(self, k, v)


def load_yaml_file(file_path):
    if not os.path.exists(file_path):
        return {}

    with open(file_path) as f:
        data = yaml.load(f, Loader=yaml.SafeLoader) or {}

    return data if isinstance(data, dict) else {}


def merge_user_config(base_conf, update_conf):
    conf = copy.deepcopy(base_conf)
    for key, value in update_conf.items():
        if key in ("ap", "sta", "profiles") and isinstance(value, dict):
            current_value = conf.get(key, {})
            if not isinstance(current_value, dict):
                current_value = {}
            merged_value = copy.deepcopy(current_value)
            merged_value.update(value)
            conf[key] = merged_value
        else:
            conf[key] = value
    return conf


def normalize_dns_list(dns_list):
    if isinstance(dns_list, str):
        dns_list = [dns_list]
    if not isinstance(dns_list, (list, tuple)):
        return []

    normalized = []
    for item in dns_list:
        value = str(item).strip()
        if value != "":
            normalized.append(value)
    return normalized


def sync_sta_from_active_profile(conf):
    profiles = conf.get("profiles", {})
    active_profile = conf.get("active_profile", "")
    sta_conf = copy.deepcopy(conf.get("sta", {}))

    if isinstance(profiles, dict) and active_profile in profiles:
        profile_conf = profiles.get(active_profile, {})
        if isinstance(profile_conf, dict):
            sta_conf.update(copy.deepcopy(profile_conf))
            if "dns" not in profile_conf and "dns" in sta_conf:
                del sta_conf["dns"]

    dns_list = normalize_dns_list(sta_conf.get("dns", []))
    if dns_list:
        sta_conf["dns"] = dns_list
    elif "dns" in sta_conf:
        del sta_conf["dns"]

    new_conf = copy.deepcopy(conf)
    new_conf["sta"] = sta_conf
    return new_conf


def load_user_config():
    conf = {}
    for config_path in (LOCAL_CONFIG_PATH, USER_CONFIG_PATH):
        conf = merge_user_config(conf, load_yaml_file(config_path))
    return conf


def save_user_config(conf):
    if not os.path.exists(USER_CONFIG_DIR):
        os.mkdir(USER_CONFIG_DIR)

    with open(USER_CONFIG_PATH, "w") as f:
        yaml.safe_dump(conf, f, allow_unicode=True, default_flow_style=False)


def load_config():
    """
    读取配置文件(read configuration file)
    """
    sn = get_sn()

    conf_file = os.path.join(sys.path[0], "default.dat")
    with open(conf_file) as f:
        conf = yaml.load(f, Loader=yaml.SafeLoader) or {}

    conf["ap"] = copy.deepcopy(conf.get("ap", {}))
    conf["sta"] = copy.deepcopy(conf.get("sta", {}))
    conf["sn"] = sn

    for config_path in (LOCAL_CONFIG_PATH, USER_CONFIG_PATH):
        conf = merge_user_config(conf, load_yaml_file(config_path))

    conf = sync_sta_from_active_profile(conf)

    if conf["ap"].get("ssid", "") == "":
        conf["ap"]["ssid"] = "HW-" + sn[-8:]

    conf = Configure(conf)
    return conf


def get_sn():
    """
    获取主板串号或者MAC等唯一id(Get the unique ID of the controller, such as the serial number or MAC address)
    """
    address = "/sys/class/net/eth0/address"
    if os.path.exists(address):
        with open(address, 'r') as f:
            serial_num = f.read().replace('\n', '').replace(':', '').upper()
            serial_num = serial_num[-10:]
    else:
        address = "/proc/device-tree/serial-number"
        if os.path.exists(address):
            with open(address, 'r') as f:
                serial_num = f.readlines()[0][-10:-1]
        else:
            serial_num = 1234567890
    return serial_num
