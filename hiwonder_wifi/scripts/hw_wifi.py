#!/usr/bin/env python3
import os
import sys
import time
import threading
import logging
import pywifi
import Jetson.GPIO as GPIO
from common import load_config, normalize_dns_list

led_on_time = 100
led_off_time = 100


def check_dependens(conf, logger):
    """
    检查项目依赖的软件是否已经安装(check whether the software dependencies of a project has been installed)
    """
    exit_ = False
    for dep in conf.dependens:
        if os.system("which {} 2>&1 > /dev/null".format(dep)) != 0:
            logger.error("{} is not installed".format(dep))
            exit_ = True
    if exit_ is True:
        sys.exit(-1)


def led_thread(conf):
    """
    控制led闪烁的线程(the thread for controlling the flashing of the LED)
    """
    global led_on_time
    global led_off_time
    local_led_on_time = 0
    local_led_off_time = 0

    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(conf.led_pin, GPIO.OUT)
    GPIO.output(conf.led_pin, 1)
    count = 0
    cycle_time = 0
    while True:
        if local_led_on_time != led_on_time or local_led_off_time != led_off_time:
            local_led_on_time = led_on_time
            local_led_off_time = led_off_time
            cycle_time = local_led_on_time + local_led_off_time
            count = 0
        if count < local_led_on_time:
            GPIO.output(conf.led_pin, 0)
            count += 1
        elif count < cycle_time:
            GPIO.output(conf.led_pin, 1)
            count += 1
        else:
            count = 0
        time.sleep(0.01)


def apply_dns(conf, logger):
    dns_list = normalize_dns_list(getattr(conf.sta, "dns", []))
    if not dns_list:
        return

    resolv_conf = "".join("nameserver {}\n".format(dns) for dns in dns_list)
    with open("/etc/resolv.conf", "w") as f:
        f.write(resolv_conf)

    logger.info("Apply static DNS: " + ", ".join(dns_list))


def request_dhcp(conf, logger):
    command = "dhclient -r {iface} > /dev/null 2>&1; dhclient {iface} > /dev/null 2>&1".format(iface=conf.iface)
    if os.system(command) != 0:
        logger.error("Failed to request DHCP lease on {}".format(conf.iface))
        return False
    return True


def wifi_manager(conf, logger):
    global led_on_time
    global led_off_time
    if conf.mode == "ap":
        led_on_time = 50
        led_off_time = 50
        os.system("pkill create_ap > /dev/null 2>&1")
        os.system("pkill hostapd > /dev/null 2>&1")
        os.system("pkill wpa_supplicant > /dev/null 2>&1")

        if type(conf.ap.password) != str:
            logger.error("Invalid ap password")
            conf.ap.password = ""
        if len(conf.ap.password) < 8:
            logger.error("password is too short")
            conf.ap.password = ""
        if type(conf.ap.ssid) != str:
            logger.error("Invalid ap ssid")
            conf.ap.ssid = ''.join(["HW-", conf.sn[-8:]])

        cmd = ''.join([
            "create_ap",
            "-n {}".format(conf.iface) if conf.ap.nat == "" else " {} {}".format(conf.iface, conf.ap.nat),
            " --ieee80211n --no-virt",
            " -g ", conf.ap.gateway,
            " --country ", conf.ap.country,
            " --freq-band ", str(conf.ap.freq_band),
            " -c ", str(conf.ap.channel),
            " ", conf.ap.ssid,
            " ", conf.ap.password,
        ])
        print(cmd)
        t = threading.Thread(target=lambda: os.system(cmd), daemon=True)
        logger.info("Create AP:" + conf.ap.ssid)
        t.start()
        t.join()
        return -1

    elif conf.mode == "sta":
        led_on_time = 5
        led_off_time = 5
        os.system("pkill create_ap > /dev/null 2>&1")
        os.system("pkill hostapd > /dev/null 2>&1")
        os.system("pkill wpa_supplicant > /dev/null 2>&1")

        logger.info("Connecting to " + conf.sta.ssid)
        t = threading.Thread(target=lambda: os.system("wpa_supplicant -iwlan0 -C /var/run/wpa_supplicant"), daemon=True)
        t.start()
        time.sleep(2)

        profile = pywifi.Profile()
        profile.auth = pywifi.const.AUTH_ALG_OPEN
        if conf.sta.ssid == "":
            profile.akm.append(pywifi.const.AKM_TYPE_NONE)
            profile.cipher = pywifi.const.CIPHER_TYPE_NONE
        else:
            profile.akm.append(getattr(pywifi.const, "AKM_TYPE_" + conf.sta.akm_type))
            profile.cipher = getattr(pywifi.const, "CIPHER_TYPE_" + conf.sta.cipher_type)

        profile.ssid = conf.sta.ssid
        profile.key = conf.sta.password

        wifi = pywifi.PyWiFi()
        iface = wifi.interfaces()[1]
        iface.remove_all_network_profiles()
        iface.scan()
        tmp_profile = iface.add_network_profile(profile)
        iface.connect(tmp_profile)

        count = 0
        while True:
            if count < conf.sta.timeout and iface.status() != pywifi.const.IFACE_CONNECTED:
                count += 1
                time.sleep(1)
            elif iface.status() == pywifi.const.IFACE_CONNECTED:
                msg = "Connected to " + conf.sta.ssid
                logger.info(msg)
                request_dhcp(conf, logger)
                apply_dns(conf, logger)
                led_on_time = 100
                led_off_time = 0
                break
            else:
                msg = "Can not connect to SSID: " + conf.sta.ssid
                logger.error(msg)
                return -2

        t.join()
        return 0
    else:
        logger.error("Invalid mode: {}".format(conf.mode))


if __name__ == "__main__":
    conf = load_config()

    logger = logging.getLogger("Hiwonder WiFi ")
    logger.setLevel(logging.DEBUG)
    log_handler = logging.FileHandler(conf.log_file)
    log_handler.setLevel(logging.INFO)
    log_formatter = logging.Formatter('%(name)s - %(asctime)s - %(levelname)s - %(message)s')
    log_handler.setFormatter(log_formatter)
    logger.addHandler(log_handler)

    check_dependens(conf, logger)

    if conf.reset_all:
        os.system("rm " + "/etc/Hiwonder/*" + " > /dev/null 2>&1")
        conf = load_config()

    if conf.led_enable:
        threading.Thread(target=led_thread, args=(conf,), daemon=True).start()

    while True:
        ret = 0
        try:
            ret = wifi_manager(conf, logger)
        except BaseException as e:
            logger.error(e)
            sys.exit(-1)
        if ret == -2:
            conf.mode = "ap"
        time.sleep(1)
