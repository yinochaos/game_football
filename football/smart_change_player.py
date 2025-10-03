import sys
import math
import pydirectinput
import time
import cv2
import numpy as np

from enum import Enum

class BallStatus(Enum):
    STOP = 0    # 停止
    PASS = 1    # 传球
    ADJUST = 2  # 带球
    #RIGHT = 3


def get_speed_status(speed):
    # 获取speed绝对值
    speed_abs = math.sqrt(speed[0] ** 2 + speed[1] ** 2)
    #print('abs speed:', speed_abs)

    if speed_abs > 40:
        ball_status = BallStatus.PASS
    elif speed_abs > 10:
        ball_status = BallStatus.ADJUST
    else:
        ball_status = BallStatus.STOP
    return ball_status, speed_abs


def smart_change_player(screen_cap):
    result = screen_cap.get_ball_speed_pos_with_all_players(delta_time=0.06)
    if result is None:
        print('can not get result')
        return
    ball_speed, ball_pos, minimap, self_players, oppo_players = result
    status, speed_abs = get_speed_status(ball_speed)
    ball_move_angel = math.atan2(ball_speed[1], ball_speed[0])*90/1.5707963267948966
    if status != BallStatus.PASS:
        return None
    return minimap, ball_speed, ball_pos
    #定位到接球人
    max_score = -100
    target_player = None
    for player in oppo_players:
        dx = player[1] + 5.5 - ball_pos[0]
        dy = player[0] + 5.5 - ball_pos[1]
        cross = dx*ball_speed[0] + dy*ball_speed[1]
        if cross < 0:
            continue
        dis = math.sqrt(dx**2 + dy**2)
        score = cross / dis
        if score > max_score:
            max_score = score
            target_player = player




