#!/usr/bin/env python3

import os
import socketserver
import json
from common import load_user_config, normalize_dns_list, save_user_config, sync_sta_from_active_profile

APP_PROFILE_NAME = "app_last"


class TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(2)
        data = None
        while True:
            try:
                if data is None:
                    data = self.request.recv(1024)
                else:
                    data += self.request.recv(1024)
                if not data:
                    pass
                else:
                    msg = str(data, encoding='utf-8')
                    try:
                        key_dict = json.loads(msg)
                    except BaseException:
                        continue
                    if 'setwifi' in key_dict:
                        wifi_payload = key_dict['setwifi']
                        if 'ssid' in wifi_payload and 'passwd' in wifi_payload:
                            update_wifi_profile(wifi_payload)
                    break
            except BaseException:
                break
        self.request.close()


class PhoneServer(socketserver.TCPServer):
    timeout = 2
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, request_handler_class):
        socketserver.TCPServer.__init__(self, server_address, request_handler_class)

    def handle_timeout(self):
        print('Timeout')


def update_wifi_profile(wifi_payload):
    conf = sync_sta_from_active_profile(load_user_config())
    profiles = conf.get('profiles', {})
    if not isinstance(profiles, dict):
        profiles = {}

    sta = {
        'ssid': wifi_payload['ssid'],
        'password': wifi_payload['passwd'],
        'timeout': conf.get('sta', {}).get('timeout', 30),
    }

    dns_list = normalize_dns_list(conf.get('sta', {}).get('dns', []))
    if dns_list:
        sta['dns'] = dns_list

    for key in ('akm_type', 'cipher_type'):
        value = conf.get('sta', {}).get(key)
        if value is not None:
            sta[key] = value

    profiles[APP_PROFILE_NAME] = sta
    conf['profiles'] = profiles
    conf['active_profile'] = APP_PROFILE_NAME
    conf['mode'] = 'sta'
    conf['sta'] = dict(sta)
    conf = sync_sta_from_active_profile(conf)
    save_user_config(conf)
    os.system("systemctl restart hw_wifi.service")


if __name__ == "__main__":
    server = PhoneServer(('0.0.0.0', 9026), TCPHandler)
    server.serve_forever()
