import sys
import math
import pydirectinput
import time
import cv2
import numpy as np
from football.screen_capture import ScreenCap, sub_frame
from football.skill_move import get_direct, set_direct
#直线花式
from football.skill_move import stop_and_forward, ball_roll_rush
#45°花式
from football.skill_move import short_bull_tail, marseille_slalom, bull_tail, danqi_zongbai
#90°花式
from football.skill_move import bolaxi_turn, ex_maijidi_turn
#其他花式
from enum import Enum

class BallStatus(Enum):
    STOP = 0    # 停止
    PASS = 1    # 传球
    ADJUST = 2  # 带球
    #RIGHT = 3
"""
当球位位置不同的时候，会采取不同的花式
1）在边线附近，采取人球分过、stop_and_forward、ball_roll_rush等花式
2）
"""
def count_connected_regions(grid_img):
    def classifer(c):
        if (c[0] < 4 or c[0] > 175) and c[1] > 30: #红色
            return 1
        return 0
    #if not grid_img or not grid_img[0]:
    #    return 0, []

    rows, cols, _ = grid_img.shape
    visited = [[False for _ in range(cols)] for _ in range(rows)]
    #region_centor[x, y], region_point_counts,h_count(邻接的水平线点数),v_count(邻接的垂直线点数)
    regions = []

    def dfs(i, j, current_region):
        if i < 0 or i >= rows or j < 0 or j >= cols or visited[i][j] or classifer(grid_img[i][j]) == 0:
            return

        visited[i][j] = True
        #print(i, j)
        #current_region.append((i, j))
        current_region[0] += i
        current_region[1] += j
        current_region[2] += 1
        if i in {16, 24}:
            current_region[4] += 1
        if j in {16, 24}:
            current_region[3] += 1
        if i in {8, 31} and j >= 16 and j <= 23:
            current_region[5] += 1
        if j in {8, 31} and i >= 16 and i <= 23:
            current_region[6] += 1
        # Check all 8 directions
        #directions = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
        directions = [(-1, 0), (0, -1), (0, 1), (1, 0)]
        for di, dj in directions:
            dfs(i + di, j + dj, current_region)

    for i in range(rows):
        for j in range(cols):
            if not visited[i][j] and classifer(grid_img[i][j]) == 1:
                current_region = [0, 0, 0, 0, 0, 0, 0]
                dfs(i, j, current_region)
                regions.append(current_region)
                #print(current_region)
    for region in regions:
        region[0] = region[0] / region[2]
        region[1] = region[1] / region[2]
    return regions

TAN_22_5 = 0.557851739

def toangel(x, y):
    r = x / (y + 1e-8)
    angel = math.atan(r)/1.5707963267948966*90
    print('angel', angel)
    angel += 90
    if y < 0:
        angel = 180 + angel
    return angel

class AutoSkillMove(object):
    def __init__(self, screen_cap, direct):
        self.screen_cap = screen_cap
        #self.direct = direct
        self.angel_direct = [0, 45, 90, 135, 180, 225, 270, 315]

    def match_direct(self, angel):
        if angel < 45:
            return (0,angel), (1, 45-angel)
        elif angel < 90:
            return (1,angel-45), (2, 90-angel)
        elif angel < 135:
            return (2,angel-90), (3, 135-angel)
        elif angel < 180:
            return (3,angel-135), (4, 180-angel)
        elif angel < 225:
            return (4,angel-180), (5, 225-angel)
        elif angel < 270:
            return (5,angel-225), (6, 270-angel)
        elif angel <= 315:
            return (6,angel-270), (7, 315-angel)
        else:
            return (7,angel-315), (0, 360-angel)

    def region_direct(self, regions, direct_set):
        direct_score = [10 for _ in range(8)]
        #region_centor[x, y], region_point_counts,h_count(邻接的水平线点数,方向是左右),v_count(邻接的垂直线点数，方向是上下)
        denfensor_positions = []
        for region in regions:
            #print('region', region)
            if region[2] <= 3:
                continue
            x, y = region[0:2]
            if region[5] >= 5:
                if x > 19.5:
                    direct_score[4] = 0
                else:
                    direct_score[0] = 0
            elif region[6] >= 5:
                if y > 19.5:
                    direct_score[2] = 0
                else:
                    direct_score[6] = 0
            if region[3] >=3 and region[4] >= 3:
                if region[2] <= 26 or region[3] + region[4] > 8:
                    if x > 19.5:
                        if y > 19.5:
                            direct_score[2] = 0
                            direct_score[3] = 0
                            direct_score[4] = 0
                        else:
                            direct_score[6] = 0
                            direct_score[5] = 0
                            direct_score[4] = 0
                    else:
                        if y > 19.5:
                            direct_score[2] = 0
                            direct_score[1] = 0
                            direct_score[0] = 0
                        else:
                            direct_score[0] = 0
                            direct_score[7] = 0
                            direct_score[6] = 0
                continue
            if region[3] >= 3:
                #delta = math.sqrt(43 - region[2]) * 3.5
                if region[2] > 36:
                    delta = 0
                elif region[2] > 28:
                    delta = 1
                elif region[2] > 16:
                    delta = 2
                else:
                    delta = 3
                if y > 19.5:
                    y -= delta
                else:
                    y += delta
            elif region[4] >= 3:
                if region[2] > 36:
                    delta = 0
                elif region[2] > 28:
                    delta = 1
                elif region[2] > 16:
                    delta = 2
                else:
                    delta = 3
                if x > 19.5:
                    x -= delta
                else:
                    x += delta

            #根据(x,y)来决定direct_score的结果
            x -= 19.5
            y -= 19.5
            #abs_x = abs(x)
            #abs_y = abs(y)
            distance = math.sqrt((x)**2+(y)**2)
            """
     (-1,-1)   (-1,0)  (-1,1)
            -,- | -,+
     (0,-1)---------(0,1)
            +,- | +,+   
     (1,-1)   (1,0)  (1,1)                 
            """
            r = x / (y + 1e-8)
            angel = math.atan(r)/1.5707963267948966*90
            angel += 90
            if y < 0:
                angel = 180 + angel
            #根据距离和角度差距来判断direct_score是否封锁
            print('before match_direct')
            matched_directs = self.match_direct(angel)
            print('after match_direct')
            for direct, delta_angel in matched_directs:
                if delta_angel < 10:
                    direct_score[direct] = 0
                elif delta_angel < 24:
                    if distance < 12:
                        direct_score[direct] = 0
                else:
                    direct_score[direct] -= 2
        return direct_score

    def analysis_position(self, to_left):
        """
        获取小地图、对手位置、等分析信息
        """
        minimap_img = self.screen_cap.getminimap()
        #print('get minimap_img')
        ball_pos = self.screen_cap.detect_ball_pos(minimap_img, to_left)
        #print('get ball_pos')
        direct_set = self.screen_cap.space_by_ball_pos(ball_pos, delta=40)
        ball_pos_img = sub_frame(
                minimap_img, (ball_pos[0]-20, ball_pos[1]-20, 40, 40))
        ball_pos_HLS_img = cv2.cvtColor(ball_pos_img, cv2.COLOR_BGR2HLS)
        #print('get ball_pos_HLS_img')
        regions = count_connected_regions(ball_pos_HLS_img)
        #print('get count_connected_regions')
        direct_scores = self.region_direct(regions, direct_set)
        #print('get direct_scores')
        return direct_scores, regions, ball_pos, ball_pos_img, minimap_img

    def best_target_directs(self, cur_direct, direct_scores):
        best_directs = []
        direct_scores[cur_direct] += 1
        direct_scores[(cur_direct+1)%8] += 1
        direct_scores[(cur_direct-1)%8] += 1
        for direct, score in enumerate(direct_scores):
            if score < 5:
                continue
            best_directs.append((direct, score))
        return sorted(best_directs, key=lambda x: -x[1])

    def skill_move(self, to_left, direct):
        cur_direct = get_direct(direct)
        try:
            direct_scores, regions, ball_pos, ball_pos_img, minimap_img = self.analysis_position(to_left)
        except Exception as e:
            print('ERROR', e)
            return None
        best_directs = self.best_target_directs(cur_direct, direct_scores)
        t = ''
        #print('best', best_directs)
        for target_direct, score in best_directs:
            if target_direct == cur_direct:
                #前方空挡
                stop_and_forward(cur_direct)
                t = 'stop_and_forward'
                #self.direct = set_direct(target_direct)
                break
            #45°空挡
            #short_bull_tail, marseille_slalom, bull_tail, danqi_zongbai
            elif target_direct == (cur_direct+1)%8:
                #right
                short_bull_tail(cur_direct, is_right=True)
                t = 'short_bull_tail'
                #self.direct = set_direct(target_direct)
                break
            elif target_direct == (cur_direct-1)%8:
                bull_tail(cur_direct, is_right=False)
                t = 'bull_tail'
                #self.direct = set_direct(target_direct)
                break
            #90°空挡
            #bolaxi_turn, ex_maijidi_turn
            elif target_direct == (cur_direct+2)%8:
                #right
                ex_maijidi_turn(cur_direct, is_right=True)
                t = 'ex_maijidi_turn'
                #self.direct = set_direct(target_direct)
                break
            elif target_direct == (cur_direct-2)%8:
                ex_maijidi_turn(cur_direct, is_right=False)
                t = 'ex_maijidi_turn'
                #self.direct = set_direct(target_direct)
                break
        #print('direct inner', self.direct)
        return t, cur_direct, target_direct, direct_scores, regions, ball_pos, ball_pos_img, minimap_img
