from re import X
import sys
import math
import pydirectinput
import win32con
import win32gui
import win32api
import win32process
import ctypes
import ctypes.wintypes
from threading import Thread, activeCount, enumerate
import time
from PIL import ImageGrab
import cv2
import numpy as np
import numba

angel_set = [-90, -45, 0, 45, 90, 135, 180, -135]


@numba.jit(nopython=True)
def get_all_pos(res):
    N, M = res.shape
    result_list = []
    for i in range(N):
        for j in range(M):
            cur = res[i][j]
            if cur < 0.18:
                if len(result_list) == 0:
                    result_list.append((i, j, cur))
                else:
                    i_l, j_l, s = result_list[-1]
                    if abs(i-i_l) + abs(j-j_l) <= 6:
                        if s > cur:
                            result_list[-1] = (i, j, cur)
                    else:
                        result_list.append((i, j, cur))
    # if len(result_list) == 0:
    #    return None
    final_result_list = []
    result_list = sorted(result_list, key=lambda x: (int(x[1]/4), int(x[0]/4)))
    final_result_list.append(result_list[0])
    for r in result_list[1:]:
        i_l, j_l, s = final_result_list[-1]
        i, j, cur = r
        if cur > 0.1 and 92 <= i <= 96 and 170 <= j <= 174:
            continue
        if abs(i-i_l) + abs(j-j_l) <= 6:
            if s > cur:
                final_result_list[-1] = (i, j, cur)
        else:
            final_result_list.append((i, j, cur))
    return final_result_list


def compute_player_space(p_0, p_1, player_result, min_dis=900):
    distances = [(p_0-p[0])**2 + (p_1-p[1])**2 for p in player_result]
    return [d for d in distances if d < min_dis]


def compute_angel(pointA, pointB):
    delta_x = pointA[0] - pointB[0]
    delta_y = pointA[1] - pointB[1]
    angel = math.atan2(delta_y, delta_x)*90/1.5707963267948966
    return angel


def compute_point_line_dis_opt(p_0, p_1, a_0, a_1, ab_0, ab_1, AB_2):
    """
    计算点p到线段[a,b]的距离
    ref : https://blog.csdn.net/qq_28087491/article/details/119239974
    """
    # 先计算AP*AB/AB^2
    AP_AB = (p_0-a_0)*ab_0 + (p_1-a_1)*ab_1
    ratio = AP_AB / AB_2
    if AP_AB < 0.0 or AP_AB > AB_2:
        return [100, 100]
    ratio = AP_AB / AB_2
    pc_0 = a_0 + ratio * ab_0
    pc_1 = a_1 + ratio * ab_1
    dis = math.sqrt((p_0-pc_0)**2 + (p_1-pc_1)**2)
    # 距离和相对位置（ratio越小距离传球球员越近，越大距离接球球员越近）
    return [dis, ratio]


def compute_min_dis(oppo_players, a_0, a_1, b_0, b_1):
    min_dis = float('inf')
    min_ratio = 100
    ab_0 = b_0-a_0
    ab_1 = b_1-a_1
    AB_2 = (ab_0)**2 + (ab_1)**2
    for p in oppo_players:
        dis = compute_point_line_dis_opt(
            p[0]+5.5, p[1]+5.5, a_0, a_1, ab_0, ab_1, AB_2)
        if dis[0] < min_dis:
            min_dis = dis[0]
            min_ratio = dis[1]
    return [min_dis, min_ratio]


def compute_point_line_dis(p_0, p_1, a_0, a_1, b_0, b_1):
    """
    计算点p到线段[a,b]的距离
    ref : https://blog.csdn.net/qq_28087491/article/details/119239974
    """
    # 先计算AP*AB/AB^2
    AB_2 = (b_0-a_0)**2 + (b_1-a_1)**2
    AP_AB = (p_0-a_0)*(b_0-a_0) + (p_1-a_1)*(b_1-a_1)
    ratio = AP_AB / AB_2
    if AP_AB < 0.0 or AP_AB > AB_2:
        return [-1, -1]
    ratio = AP_AB / AB_2
    pc_0 = a_0 + ratio * (b_0-a_0)
    pc_1 = a_1 + ratio * (b_1-a_1)
    dis = math.sqrt((p_0-pc_0)**2 + (p_1-pc_1)**2)
    # 距离和相对位置（ratio越小距离传球球员越近，越大距离接球球员越近）
    return [dis, ratio]

#def deep_scoring(player_info, num, to_left=True):
#    111

def scoring(player_info, num, to_left=True):
    delta_angel, y, x, dis_pass_line, ratio, player_space, dis = player_info
    if to_left:
        target_point = [20, 100]
    else:
        target_point = [340, 100]
    if abs(delta_angel) > 15:
        return 0, 0
    if len(player_space) > 0:
        return 0, 0
    if dis < 750:
        return 0, -1
    if dis_pass_line < 10:
        return 0, -1
    score = 10.0 / math.sqrt((target_point[0]-x)**2+(target_point[1]-y)**2) 
    return score, 1

def find_all_pass_players(ball_pos, self_players, oppo_player, player_direct, to_left=True):
    # 过滤传球角度
    # 计算当前球员面向角度
    player_face_angel = angel_set[player_direct]
    candidate_dict = {}
    for self_player in self_players:
        angel = compute_angel(
            (self_player[1]+5.5, self_player[0]+5.5), ball_pos)
        delta_angel = angel - player_face_angel
        if delta_angel < -180:
            delta_angel += 360
        if delta_angel > 120 or delta_angel < -120:
            continue
        if delta_angel < 0:
            if delta_angel < -67.5:
                direct = (player_direct-2) % 8
                delta_angel += 90
            elif delta_angel < -22.5:
                direct = (player_direct-1) % 8
                delta_angel += 45
            else:
                direct = player_direct
        else:
            if delta_angel > 67.5:
                direct = (player_direct+2) % 8
                delta_angel -= 90
            elif delta_angel > 22.5:
                direct = (player_direct+1) % 8
                delta_angel -= 45
            else:
                direct = player_direct
        if direct not in candidate_dict:
            candidate_dict[direct] = []
        dis_pass_line, ratio = compute_min_dis(
            oppo_player, ball_pos[1], ball_pos[0], self_player[0]+5.5, self_player[1]+5.5)
        player_space = compute_player_space(
            self_player[0], self_player[1], oppo_player, min_dis=380)
        dis = (ball_pos[1]-self_player[0]-5.5)**2 + (ball_pos[0]-self_player[1]-5.5)**2
        candidate_dict[direct].append(
            [delta_angel, self_player[0]+5.5, self_player[1]+5.5, dis_pass_line, ratio, player_space, dis])
    return candidate_dict

def rank_candidate(candidate_dict, pass_direct, player_direct, to_left=True):
    def get_target_player(pass_players, to_left):
        num = len(pass_players)
        max_score = -1
        target_player = None
        for player in pass_players:
            #print('direct', pass_direct, 'player', player)
            score, t = scoring(player, num, to_left)
            if t != 1:
                continue
            if score > max_score:
                max_score = score
                target_player = player
        if target_player is not None:
            return target_player
        return None
    if pass_direct in candidate_dict:
        pass_players = candidate_dict[pass_direct]
        target_player = get_target_player(pass_players, to_left)
        if target_player is not None:
            return target_player, pass_direct
    if player_direct != pass_direct and player_direct in candidate_dict:
        pass_players = candidate_dict[player_direct]
        target_player = get_target_player(pass_players, to_left)
        if target_player is not None:
            return target_player, player_direct
    for direct in [(player_direct+1)%8, (player_direct-1)%8, (player_direct+2)%8, (player_direct-2)%8]:
        if direct == pass_direct or direct not in candidate_dict:
             continue
        pass_players = candidate_dict[direct]
        target_player = get_target_player(pass_players, to_left)
        if target_player is not None:
            return target_player, direct
    return None, None

    
def get_pass_by_direct(screen_cap, player_direct, direct_fn, direct_fn_bk, to_left=True):
    # 获取球速，球位置，小地图，本方队友球员，对方球员
    #print('get_pass_by_direct')
    BEG_TIME = time.perf_counter()
    result = screen_cap.get_ball_speed_pos_with_all_players(delta_time=0.04)
    END_TIME = time.perf_counter()
    #print('get_pass_by_direct time cost', END_TIME-BEG_TIME)

    if result is None:
        print('can not get result')
        return None
    ball_speed, ball_pos, minimap, self_players, oppo_players = result
    #print('ball_speed:', ball_speed)
    pass_direct = direct_fn()
    if pass_direct is None:
        pass_direct = direct_fn_bk()
    speed_abs = math.sqrt(ball_speed[0] ** 2 + ball_speed[1] ** 2)
    #print('ball speed', speed_abs, 'pass direct', pass_direct)
    if speed_abs > 1.0:
        #修正player_direct
        ball_move_angel = math.atan2(ball_speed[1], ball_speed[0])*90/1.5707963267948966
        for i in range(8):
            delta_angel = ball_move_angel - angel_set[i]
            if delta_angel < -180:
                delta_angel += 360
            if abs(delta_angel) < 22:
                player_direct = i
                print('fix player direct', player_direct, delta_angel)
                break
    #print('TTT play direct', player_direct, 'pass direct', pass_direct)

    candidate_dict = find_all_pass_players(
        ball_pos, self_players, oppo_players, player_direct)
    
    target_player, direct = rank_candidate(candidate_dict, pass_direct, player_direct, to_left)
    if target_player is None:
        return None
    if target_player[6] > 7201.5625:#  (1.575*50)**2 = 6201.5625
        pass_way = 'zs'
        pass_degree = 0.3
    elif target_player[6] > 3725.0:#(0.9*50)**2 2025.0
        pass_way = 'zs'
        pass_degree = 0.2
    else:
        pass_way = 'zs'
        pass_degree = 0.1
    dump_info = ( minimap, pass_direct, player_direct, ball_speed, ball_pos, minimap, self_players, oppo_players)
    return target_player, pass_way, pass_degree, direct, pass_direct, dump_info



          
    #return ball_speed, ball_pos, minimap, self_players, oppo_players, pass_direct, player_direct
    # 获取当前可传球的球员位置的候选列表List（palyer_pos，speed, oppo_nums, min_oppo_dis）
    # 计算每位球员候选的传球准确性和接球安全性，并且确定传球方式
    #   - 遍历传球方式ZA、A、QW、CQW、ZQW、W、S、ZS
    #   - 根据传球方式和球员位置关系，确定传球方向和力度
    #   - 通过传球方向和力度来确定传球准确性和传球成功率（能不能传的到）
    #   - 计算接球安全性（接球后不容易被压缩空间or断球）
    # return pass_direct, pass_way, pass_degree