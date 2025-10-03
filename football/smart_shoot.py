from re import X
import math
import pydirectinput
import ctypes
import ctypes.wintypes
import time
import numpy as np
winmm = ctypes.WinDLL('winmm')

def check_should_shoot(dis_x, dis_y, dis, angel):
    """
    检查射门区域是否适合射门，不适合的话，则需要调用wfake_shoot_end or wec_shoot_end
    适合射门的区域有，小禁区，
    return region_id
    0: 不适合的区域
    1: 小禁区内
    2: 大禁区
    3: 禁区外
    """
    if angel > 1.5:
        return 0
    if dis_x >= 150:
        return 0
    if dis >= 165.0:
        return 0
    if dis_y <= 28 and dis_x <= 46:
        return 1
    if dis_x <= 64 and dis_y <= 35:
        return 2
    else:
        return 3


def get_direct(direct):
    direct_index = np.argsort(direct)
    top1_direct = direct_index[3]
    top2_direct = direct_index[2]
    if direct[top1_direct] - direct[top2_direct] > 0.05:
        return top1_direct * 2
    if (top1_direct + top2_direct) % 2 == 0:
        print(direct, top1_direct, top2_direct)
        return None
    if (top1_direct == 0 and top2_direct == 3) or (top1_direct == 3 and top2_direct == 0):
        return 7
    return (top1_direct + top2_direct)

def shoot_direct_get(direct, pos_x, pos_y_r, is_to_left=True, is_right_foot=True):
    """
    return [ZD方向, 射门时间, D方向, 射门时间]
    """
    def get_zd_time(pos_x, pos_y_r):
        dis = math.sqrt(pos_x*pos_x+1.3*pos_y_r*pos_y_r)
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            delta_time = 0.30
        else:
            delta_time = 0.16 + 0.14*(dis-50)/80
        if delta_time > 0.26:
            delta_time = delta_time - 0.1
        return delta_time
    def get_cd_time(pos_x, pos_y_r):
        dis = math.sqrt(pos_x*pos_x+0.9*pos_y_r*pos_y_r)
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            delta_time = 0.30
        else:
            delta_time = 0.16 + 0.14*(dis-50)/80
        return delta_time
    is_up_direct = False
    if direct in {0,1,7}:
        is_up_direct = True
    else:
        is_up_direct = False
    #@TODO fix is_right_foot
    if is_up_direct:
        pos_y_r += 15
        zd_direct = 0
        cd_direct = 4
    else:
        pos_y_r -= 15
        zd_direct = 4
        cd_direct = 0
    zd_time = get_zd_time(pos_x, pos_y_r)
    cd_time= get_cd_time(pos_x, pos_y_r)
    return zd_direct, zd_time, cd_direct, cd_time

"""
pos
ZD/CD  : C
ZDD : Z
DD : D
x=0     x=20    x=40   x=60 
------------------------     y=0

           CCCCCCCCCCCCC
------------------------ y=40
        CCCCCCCCCCCCCCC|CCC
-------- y=75CCCCCCCCCC|CCC
        |CCCCCCCCCCCCCC|CCC
= 85    |CCCCCCCCCCCCCC|CCC
        |       *      |y=100
= 105   |              |
        |              |
-------- y=125         |
                       |    
------------------------ y=160     


------------------------     y=200
"""

def check_shoot_type_domain(pos_x, pos_y):
    pass

def get_commonshoot_action(direct, pos_x, pos_y_r, goalkeeper_pos, is_to_left=True, is_right_foot=True):
    def get_zd_time(pos_x, pos_y_r):
        dis = math.sqrt(pos_x*pos_x+1.2*pos_y_r*pos_y_r)
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            delta_time = 0.30
        else:
            delta_time = 0.16 + 0.14*(dis-50)/80
        return delta_time
    def get_cd_time(pos_x, pos_y_r):
        dis = math.sqrt(pos_x*pos_x+0.9*pos_y_r*pos_y_r)
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            delta_time = 0.30
        else:
            delta_time = 0.16 + 0.14*(dis-50)/80
        return delta_time
    def get_shoot_direct_and_type(pos_x, pos_y_r, player_direct, goalkeeper_pos=None):
        shoot_direct = 4 # DOWN
        shoot_key = 'c'
        if goalkeeper_pos is None:
            #打远角度
            if player_direct in {0,1,7}:
                shoot_direct = 0
                shoot_key = 's'
            elif player_direct in {4,3,5}:
                shoot_direct = 4
                shoot_key = 's'
            else:
                shoot_key = 'c'
                if pos_y_r <= 0:
                    shoot_direct = 0
                else:
                    shoot_direct = 4
            return shoot_direct, shoot_key
        if goalkeeper_pos[1] > 100:
            shoot_direct = 0 # UP
            if player_direct in {0,1,7}:
                shoot_key = 's'
        else:
            if player_direct in {4,3,5}:
                shoot_key = 's'
        return shoot_direct, shoot_key
    shoot_direct, shoot_key = get_shoot_direct_and_type(pos_x, pos_y_r, direct, goalkeeper_pos)
    is_up_direct = False
    if direct in {0,1,7}:
        is_up_direct = True
    else:
        is_up_direct = False
    #@TODO fix is_right_foot
    if shoot_direct == 0:
        pos_y_r += 15
    else:
        pos_y_r -= 15
    if shoot_key == 's':
        shoot_time = get_zd_time(pos_x, pos_y_r)
    else:
        shoot_time= get_cd_time(pos_x, pos_y_r)
    return shoot_direct, shoot_key, shoot_time

def smart_shoot(screen_cap, is_to_left=True, is_right_foot=True, direct=None):
    """
    @TODO
    step1：首先根据射门的位置来确定射门方式:
    1) 距离很近
    2）适合DD的位置
    3）适合CD或者ZD的位置
    step2：确定射门方向和具体的射门方式按键 @TODO
    1) 近角度，暴射门 2~2.5 ，近门柱
    2) DD射门，更新检测当前位置信息，如果不适合射门，则转变为假射停球，油炸丸子往空挡位置走，再次更新射门角度，选择打门
    3) 禁区外ZD和CD射门，更新检测当前位置信息，如果不适合射门，射门可以通过shift拉球来增加射门角度,再继续ZD
    """
    pydirectinput.keyDown('a', _pause=False)
    begtime = time.perf_counter()
    #计算射门时间
    goal_keeper_pos_a = None
    goal_keeper_pos_b = None
    pos_x = None
    try:
        minimap_img = screen_cap.getminimap()
        pos_x, pos_y = screen_cap.detect_ball_pos(minimap_img, is_to_left)
        
        #获取当前player的方向,是否是近角度
        pos_y_r = pos_y - 100
        if pos_x > 180:
            pos_x = 360 - pos_x
        goal_keeper_pos_a = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
        shoot_direct, shoot_key, delta_time = get_commonshoot_action(direct, pos_x, pos_y_r, goal_keeper_pos_a, is_to_left, is_right_foot)
    except Exception as e:

        print('fail', e)
        if pos_x is not None:
            shoot_direct, shoot_key, delta_time = get_commonshoot_action(direct, pos_x, pos_y_r, None, is_to_left, is_right_foot)
            print('shoot')
        else:
            time.sleep(0.07)
            pydirectinput.keyDown('x', _pause=False)
            time.sleep(0.08)
            pydirectinput.keyUp('x', _pause=False)
            time.sleep(0.07)
            pydirectinput.keyUp('a', _pause=False)
            print('stop')
            return
    #try:
    #    goal_keeper_pos_b = screen_cap.detect_goalkeeper_pos(
    #                minimap_img, is_to_left=is_to_left, is_self=False)
    #except:
    #    goal_keeper_pos_b = goal_keeper_pos_a
        #print('same')
    pydirectinput.keyDown(shoot_key, _pause=False)
    if shoot_direct == 0:
        direct_key = 'up'
    else:
        direct_key = 'down'
    pydirectinput.keyDown(direct_key, _pause=False)
    is_release_direct_key = True
    if delta_time > 0.24 and shoot_key == 's':
        t = 0.24 - time.perf_counter() + begtime
        if t > 0:
            time.sleep(t)
        is_release_direct_key = False
        pydirectinput.keyUp(direct_key, _pause=False)
    if delta_time-(time.perf_counter()-begtime) > 0:
        winmm.timeBeginPeriod(1)
        #time.sleep(delta_time-0.04-(time.perf_counter()-begtime))
        time.sleep(delta_time-(time.perf_counter()-begtime))
        winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a', _pause=False)
    pydirectinput.keyUp(shoot_key, _pause=False)
    if shoot_key == 'c':
        time.sleep(0.1)
    if is_release_direct_key:
        pydirectinput.keyUp(direct_key, _pause=False)
    goal_keeper_pos = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
    print('direct', direct)
    #print(shoot_key+'d shoot', direct_key, 'time', delta_time, 'ball pos', (pos_x, pos_y), 'keeper pos', goal_keeper_pos_a, goal_keeper_pos_b, goal_keeper_pos)
    print(shoot_key+'d shoot', direct_key, 'time', delta_time, 'ball pos', (pos_x, pos_y), 'keeper pos', goal_keeper_pos_a, goal_keeper_pos)
    # 射门方式 射门方向 射门力度 球员位置 球员方向 守门员位置 
    return '\t'.join([shoot_key, direct_key, str(delta_time), str(pos_x)+','+str(pos_y), str(direct), str(goal_keeper_pos)])
