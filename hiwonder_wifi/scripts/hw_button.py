#!/usr/bin/env python3
import os, sys, time
import Jetson.GPIO as GPIO

key1_pin = 25
#key1_pin = 22

def reset_wifi():
    os.system("rm /etc/Hiwonder/* -rf > /dev/null 2>&1")
    os.system("systemctl restart hw_wifi.service > /dev/null 2>&1")

if __name__ == "__main__":
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(key1_pin, GPIO.IN)
 #   GPIO.setup(key2_pin, GPIO.IN)

    key1_pressed = False
    count = 0
    while True:
        if GPIO.input(key1_pin) == GPIO.LOW:
            time.sleep(0.05)
            if GPIO.input(key1_pin) == GPIO.LOW:
                if key1_pressed == False:
                    key1_pressed = True
                    count = 0
                else:
                    count += 1
                    if count == 60:
                        count = 0
                        key1_pressed = False
                        reset_wifi()
            else:
                count = 0
                key1_pressed = False
                continue
        else:
            count = 0
            key1_pressed = False
            time.sleep(0.05)
