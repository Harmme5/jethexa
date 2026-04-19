#!/usr/bin/env python3

import os
import sys
import getopt
import socket
from common import get_sn

if __name__ == "__main__":
    host = '0.0.0.0'
    port = 9027
    robot_type = "SPIDER"
    sn = get_sn()
    try:
        opts, argsa = getopt.getopt(sys.argv[1:], "ht:a:p:", [])
    except getopt.GetoptError:
        print('example: hw_find.py -t SPIDER')
        sys.exit(2)
    for opt, arg in opts:
        if opt == '-h':
            print('example: hw_find.py -t SPIDER')
            sys.exit()
        elif opt == '-t':
            robot_type = arg
        elif opt == '-a':
            host = arg
        elif opt == '-p':
            port = int(arg)
        else:
            print(opt)
            print("unknow argument" + "\"" + str(opt) + "\"")
    addr = (host, port)
    udpServer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udpServer.bind(addr)
    sn = (get_sn()[-8:] + "00000000000000000000000000")[:32]
    while True:
        data, addr = udpServer.recvfrom(1024)
        msg = str(data, encoding = 'utf-8')
        if msg == "LOBOT_NET_DISCOVER":
            udpServer.sendto(bytes(robot_type +":" + sn + "\n", encoding='utf-8'),addr)
