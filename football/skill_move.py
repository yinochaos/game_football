from re import X
import sys
import math
import pydirectinput
import random
import win32con
import win32gui
import win32api
import win32process
import ctypes
import ctypes.wintypes
from threading import Thread, activeCount, enumerate
import time
import cv2
#import numba
import numpy as np
import collections
from typing import List

PosLog = collections.namedtuple(
    'PosLog', ['img', 'ball_pos', 'ball_img', 'time', 'skill', 'direct', 'cur_direct'])

PassLog = collections.namedtuple('PassLog', ['img_list', 'pass_direct', 'player_direct', 'pass_key', 'degree'])

pass_key = 'x'
long_pass_key = 'd'
# direct
# 0 : up
# 1 : up right
# 2 : right
# 3 : down right
# 4 : down
# 5 : down left
# 6 : left
# 7 : up left


def make_direct_array(n=40, l=16):
    def area(i, j):
        if 17 <= i <= 23:
            if 10 <= j <= 31:
                return -1
            elif j < 10:
                return 6  # up
            else:
                return 2  # down
        elif 17 <= j <= 23:
            if 10 <= i <= 31:
                return -1
            elif i < 10:
                return 0  # left
            else:
                return 4  # right
        else:
            new_i = i
            if i > 23:
                new_i -= 7
            new_j = j
            if j > 23:
                new_j -= 7
            new_i -= 16.5
            new_j -= 16.5
            angel = math.atan2(new_i, new_j) + 3.141592654/8 + 3.141592654
            angel_n = (int(angel/3.141592654*4) + 6) % 8
            #print(angel, angel_n, i, j)
            return angel_n
    a = np.zeros([n, n], dtype='int32')
    # print('====')
    for i in range(n):
        for j in range(n):
            a[i][j] = int(area(i, j))
    return a


def make_inner_array(n=40, dis=170):
    centor = (n-1)/2.0
    a = np.zeros([n, n], dtype='int32')
    for i in range(n):
        for j in range(n):
            if (i-centor)**2 + (j-centor)**2 <= dis:
                a[i][j] = 1
    return a


direct_array = make_direct_array(n=40, l=16)
inner_array = make_inner_array(n=40, dis=170)


def detect_direct_space_fast(img, cur_direct, valid_direct_set, is_to_left=True):
    print('shape_img', img.shape)
    direct_array_t = direct_array[:, :, np.newaxis]
    inner_array_t = inner_array[:, :, np.newaxis]
    print('d_shape', direct_array_t.shape)
    print('inner_shape', inner_array_t.shape)
    big_array = np.concatenate((img, direct_array_t, inner_array_t), axis=2)
    print('shape', big_array.shape)


def sort_direct(cur_direct, safe_spaces, ball_pos, is_to_left=True):
    """

    """
    def add_score(safe_spaces, scores):
        for i in range(8):
            safe_spaces[i][3] += scores[i]
    #score = 进攻方向得分(根据ball_pos确定方向得分) - 安全距离得分(10/safe_dis,值域[0, 0.5, 2]) + random_score([0, 0.5])
    # random 得分
    # for i in range(8):
    #    safe_spaces[i][3] += random.random()*0.3 - 10.0 / \
    #        safe_spaces[i][0] * 0.1 # random 得分 - 安全距离得分
    # 进攻方向得分, 大禁区前，都是进攻方向
    if is_to_left:
        if ball_pos[0] > 50:
            add_score(safe_spaces, [0.3, 0, 0, 0, 0.3, 1, 1.1, 1])
        elif ball_pos[1] < 80:
            add_score(safe_spaces, [0, 0, 0.3, 1, 1.1, 1, 0.3, 0])
        elif ball_pos[1] > 120:
            add_score(safe_spaces, [1.1, 1, 0.3, 0, 0, 0, 0.3, 1])
        # else:
        #    add_score(safe_spaces, [0,0,0,0,0,0,0,0])
    else:
        if 360 - ball_pos[0] > 50:
            add_score(safe_spaces, [0.3, 1, 1.1, 1, 0.3, 0, 0, 0])
        elif ball_pos[1] < 80:
            add_score(safe_spaces, [0, 0, 0.3, 1, 1.1, 1, 0.3, 0])
        elif ball_pos[1] > 120:
            add_score(safe_spaces, [1.1, 1, 0.3, 0, 0, 0, 0.3, 1])
    return sorted(safe_spaces, key=lambda x: x[3], reverse=True)

# def detect_direct_safe_space(img, valid_direct_space , mini_safe_dis=6):
#    #detect_result = [[valid_direct_space[i], 0, [0, 0], 0, i] for i in range(8)]
#    return _detect_direct_safe_space(img, valid_direct_space)

# @numba.jit(nopython=True)


def detect_direct_safe_space(img, valid_direct_space: List, mini_safe_dis=6):
    """
    检测8个方向的距离函数

    return : [(safe_distance(安全距离), opponent_points（对手点数）, opponent_centor（对手位置中心）,score, 方向) ,...,...]
    """
    def classifer(c):
        # if 92 <= c[0] <= 114: # 墨蓝色
        #if c[0] > 175:  # 红色
        if (c[0] < 4 or c[0] > 175) and c[1] > 30: #红色
            return 4
        return 5

    def point_dis(direct, i, j, c=19.5):
        i -= c
        j -= c
        if direct in {0, 4}:
            return abs(i)
        elif direct in {2, 6}:
            return abs(j)
        elif direct in {1, 5}:
            return abs(i-j)*0.7
        elif direct in {3, 7}:
            return abs(i+j)*0.7
    H, W, _ = img.shape
    detect_result = [[valid_direct_space[i], 0, [0, 0], 0, i]
                     for i in range(8)]
    for i in range(H):
        for j in range(W):
            r = direct_array[i, j]
            if r == -1:
                #img[i][j][0] = 255
                #img[i][j][1] = 255
                #img[i][j][2] = 255
                continue
            # if detect_result[r][0] <= mini_safe_dis:
            #    img[i][j][0] = 255
            #    img[i][j][1] = 255
            #    img[i][j][2] = 255
            #    continue
            c = classifer(img[i][j])
            if c == 4:
                detect_result[r][2][0] += i
                detect_result[r][2][1] += j
                detect_result[r][1] += 1
                detect_result[r][0] = min(
                    detect_result[r][0], point_dis(r, i, j))
            # else:
            #    img[i][j][0] = 255
            #    img[i][j][1] = 255
            #    img[i][j][2] = 255
    # result : (min_dis, count, (sum_i/count, sum_j/count))
    for i in range(len(detect_result)):
        detect_result[i][2][0] /= (detect_result[i][1]+0.0001)
        detect_result[i][2][1] /= (detect_result[i][1]+0.0001)
    return detect_result


"""

def _detect_direct_safe_space(img, detect_result , mini_safe_dis=6):
    ""
    检测8个方向的距离函数

    return : [(safe_distance(安全距离), opponent_points（对手点数）, opponent_centor（对手位置中心）, score, 方向) ,...,...]
    ""
    def classifer(c):
        # if 92 <= c[0] <= 114: # 墨蓝色
        if c[0] > 175:  # 红色
            return 4
        return 5

    def point_dis(direct, i, j, c=19.5):
        i -= c
        j -= c
        if direct in {0, 4}:
            return abs(i)
        elif direct in {2, 6}:
            return abs(j)
        elif direct in {1, 5}:
            return abs(i-j)*0.7
        elif direct in {3, 7}:
            return abs(i+j)*0.7
    H, W, _ = img.shape
    
    for i in range(H):
        for j in range(W):
            r = direct_array[i, j]
            if r == -1:
                img[i][j][0] = 255
                img[i][j][1] = 255
                img[i][j][2] = 255
                continue
            # if detect_result[r][0] <= mini_safe_dis:
            #    img[i][j][0] = 255
            #    img[i][j][1] = 255
            #    img[i][j][2] = 255
            #    continue
            c = classifer(img[i][j])
            if c == 4:
                detect_result[r][2][0] += i
                detect_result[r][2][1] += j
                detect_result[r][1] += 1
                detect_result[r][0] = min(
                    detect_result[r][0], point_dis(r, i, j))
            else:
                img[i][j][0] = 255
                img[i][j][1] = 255
                img[i][j][2] = 255
    return detect_result
"""


def detect_direct_space(img, cur_direct, valid_direct_set, is_to_left=True):

    def is_inner(i, j, t=408):
        i = abs(i-19.5)
        j = abs(j-19.5)
        return i*i+j*j <= t

    def is_mask(c, i, j):
        if c == 2:
            if 8 <= i <= 32 and 17 <= j <= 24:
                c = 1
            elif 8 <= j <= 32 and 17 <= i <= 23:
                c = 1
        return c

    def classifer(c):
        if 92 <= c[0] <= 114:
            # 墨蓝色
            return 4
        return 5

    def classifer_org(c):
        if 1 < c[0] <= 24 and 250 <= c[2]:
            # 黄色十字光标
            return 1
        elif c[1] <= 10:
            # 黑色
            return 2
        elif c[1] >= 200:
            # 白色
            return 2
        elif 40 <= c[0] <= 45:
            # 草皮背景颜色
            return 0
        elif (c[0] <= 5 and c[1] > 1) or c[0] >= 175:
            # 红色
            return 3
        elif 92 <= c[0] <= 114:
            # 墨蓝色
            return 4
        return 5
    H, W, _ = img.shape
    # for i in range(H):
    #    o = ''.join([str(is_mask(classifer(img[i][j]),i,j)) for j in range(W)])
    #    print(i, o)
    # for i in range(H):
    #    o = ','.join([str(is_mask(classifer(img[i][j]),i,j)) for j in range(W)])
    #    print('['+o+'],')
    detect_result = [[[0, 0], 0, [0, 0], 0] for _ in range(8)]
    for i in range(H):
        for j in range(W):
            r = direct_array[i, j]
            if r == -1:
                continue
            c = classifer(img[i][j])
            if c == 4:
                detect_result[r][0][0] += i
                detect_result[r][0][1] += j
                detect_result[r][1] += 1
                if is_inner(i, j, 238):
                    detect_result[r][2][0] += i
                    detect_result[r][2][1] += j
                    detect_result[r][3] += 1
                    #print(r, detect_result[r][3])
    for r in range(8):
        n = detect_result[r][1]
        if n > 0:
            detect_result[r][0][0] /= n
            detect_result[r][0][1] /= n
        n = detect_result[r][3]
        if n > 0:
            detect_result[r][2][0] /= n
            detect_result[r][2][1] /= n
    direct_result = []  # score, direct, is_all_empty
    if is_to_left:
        target_direct = 6
    else:
        target_direct = 2
    # return detect_result
    for i in range(8):
        #print(i, 'alls',detect_result[i][1], 'inners', detect_result[i][3])
        if i in valid_direct_set and detect_result[i][3] <= 0:
            direct_result.append(
                [abs(i-target_direct), i, detect_result[i][1]])
    return sorted(direct_result)


default_time = 0.10


def control_direct_up(t=default_time):
    pydirectinput.keyDown('up', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('up', _pause=False)


def control_direct_up_right(t=default_time):
    pydirectinput.keyDown('up', _pause=False)
    pydirectinput.keyDown('right', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('up', _pause=False)
    pydirectinput.keyUp('right', _pause=False)


def control_direct_right(t=default_time):
    pydirectinput.keyDown('right', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('right', _pause=False)


def control_direct_down_right(t=default_time):
    pydirectinput.keyDown('down', _pause=False)
    pydirectinput.keyDown('right', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('down', _pause=False)
    pydirectinput.keyUp('right', _pause=False)


def control_direct_down(t=default_time):
    pydirectinput.keyDown('down', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('down', _pause=False)


def control_direct_down_left(t=default_time):
    pydirectinput.keyDown('down', _pause=False)
    pydirectinput.keyDown('left', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('down', _pause=False)
    pydirectinput.keyUp('left', _pause=False)


def control_direct_left(t=default_time):
    pydirectinput.keyDown('left', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('left', _pause=False)


def control_direct_up_left(t=default_time):
    pydirectinput.keyDown('up', _pause=False)
    pydirectinput.keyDown('left', _pause=False)
    time.sleep(t)
    pydirectinput.keyUp('up', _pause=False)
    pydirectinput.keyUp('left', _pause=False)


direct_func = [
    control_direct_up,          # 0
    control_direct_up_right,    # 1
    control_direct_right,       # 2
    control_direct_down_right,  # 3
    control_direct_down,        # 4
    control_direct_down_left,   # 5
    control_direct_left,        # 6
    control_direct_up_left      # 7
]

direct_map = [
    ['up'],             # 0
    ['up', 'right'],     # 1
    ['right'],          # 2
    ['down', 'right'],   # 3
    ['down'],           # 4
    ['down', 'left'],   # 5
    ['left'],           # 6
    ['up', 'left']      # 7
]

def EC_move():
    pydirectinput.keyDown('e')
    pydirectinput.keyDown('c')
    time.sleep(0.08)
    pydirectinput.keyUp('c')
    pydirectinput.keyUp('e')
def direct_press(direct, t):
    keys = direct_map[direct % 8]
    # time.sleep(0.12)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(t)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)

def set_direct(target_direct):
    direct = [0, 0, 0, 0]
    if target_direct == 0:
        direct = [1, 0, 0, 0]
    elif target_direct == 1:
        direct = [1, 1, 0, 0]
    elif target_direct == 2:
        direct = [0, 1, 0, 0]
    elif target_direct == 3:
        direct = [0, 1, 1, 0]
    elif target_direct == 4:
        direct = [0, 0, 1, 0]
    elif target_direct == 5:
        direct = [0, 0, 1, 1]
    elif target_direct == 6:
        direct = [0, 0, 0, 1]
    elif target_direct == 7:
        direct = [1, 0, 0, 1]
    return direct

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

# 前后脚磕球

def Q_forward_keqiu(directA, is_right=True):
    directB = (directA+4) % 8
    pydirectinput.keyDown('shift')
    pydirectinput.keyDown('q')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('q')
    pydirectinput.keyUp('shift')

def forward_keqiu(directA, is_right=True):
    directB = (directA+4) % 8
    pydirectinput.keyDown('shift')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')

def ballroll_forward(directA, is_right=True):
    if is_right:
        direct = (directA+2)%8
        directB = (directA+1)%8
    else:
        direct = (directA-2)%8
        directB = (directA-1)%8
    pydirectinput.keyDown('shift')
    direct_func[direct](t=0.3)
    pydirectinput.keyUp('shift')
    direct_func[directA](t=0.1)
    time.sleep(0.3)
    forward_keqiu(directB, is_right)
# ballroll磕球


def ballroll_keqiu(directA, is_right=True):
    if is_right:
        directA = (directA+2) % 8
    else:
        directA = (directA-2) % 8
    directB = (directA+4) % 8
    pydirectinput.keyDown('shift')
    direct_func[directA](t=0.33)
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')

# 麦吉德转身


def maijidi_turn(directA, is_right=True):
    if is_right:
        directB = (directA+2) % 8
    else:
        directB = (directA-2) % 8
    pydirectinput.keyDown('shift')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')

# ball roll氮气加速


def ballroll(directA, is_right=True):
    if is_right:
        directB = (directA + 2) % 8
    else:
        directB = (directA - 2) % 8
    keys = direct_map[directB]
    pydirectinput.keyDown('shift', _pause=False)
    time.sleep(0.02)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.38)  # 0.58
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('shift', _pause=False)

    pydirectinput.keyDown('q')
    keys = direct_map[(directA+1) % 8]
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.015)
    time.sleep(0.010)
    pydirectinput.keyUp('q')
    time.sleep(0.01)
    pydirectinput.keyDown('e')
    time.sleep(0.6)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('e')


# 假射
def q_fake_shoot(directA, directB):
    pydirectinput.keyDown('q')
    time.sleep(0.015)
    directB = directB % 8
    keys = direct_map[directB]
    pydirectinput.keyDown(long_pass_key)
    time.sleep(0.12)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    pydirectinput.keyDown(pass_key)
    time.sleep(0.05)
    pydirectinput.keyUp(pass_key)
    pydirectinput.keyUp(long_pass_key)
    time.sleep(0.05)
    pydirectinput.keyUp('q')
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)


# 假射
def fake_shoot(directA, directB):
    # pydirectinput.keyDown('q')
    # time.sleep(0.015)
    directB = directB % 8
    keys = direct_map[directB]
    pydirectinput.keyDown(long_pass_key)
    time.sleep(0.12)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    pydirectinput.keyDown(pass_key)
    time.sleep(0.05)
    pydirectinput.keyUp(pass_key)
    pydirectinput.keyUp(long_pass_key)
    time.sleep(0.05)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    # pydirectinput.keyUp('q')


def fake_shoot_stop():
    # pydirectinput.keyDown('q')
    # time.sleep(0.015)
    pydirectinput.keyDown(long_pass_key)
    time.sleep(0.12)
    pydirectinput.keyDown(pass_key)
    time.sleep(0.05)
    pydirectinput.keyUp(pass_key)
    pydirectinput.keyUp(long_pass_key)

# tornado ,龙卷风


def tornado_turn_around(directA, is_right=True):
    #directA = (directA + 4)%8
    if is_right:
        directB = (directA + 2) % 8
    else:
        directB = (directA - 2) % 8
    pydirectinput.keyDown('shift')
    pydirectinput.keyDown('s')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('s')
    pydirectinput.keyUp('shift')
    print('move ', direct_func[directA].__name__,
          direct_func[directB].__name__)
# 三触转身


def tritouch_turn_around(directA, is_right=True):
    directA = (directA + 4) % 8
    if is_right:
        directB = (directA + 2) % 8
    else:
        directB = (directA - 2) % 8
    pydirectinput.keyDown('shift')
    pydirectinput.keyDown('c')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('c')
    pydirectinput.keyUp('shift')
    return directA
    #print('move ', direct_func[directA].__name__,
    #      direct_func[directB].__name__)

# V字拉球，需要停止 ，45度


def v_drive(directA, is_right=True):
    if is_right:
        directA = (directA + 1) % 8
    else:
        directA = (directA - 1) % 8
    directs = direct_map[directA]
    pydirectinput.keyDown('e')
    for d in directs:
        pydirectinput.keyDown(d, _pause=False)
    pydirectinput.keyDown(long_pass_key)
    time.sleep(0.09)
    pydirectinput.keyDown(pass_key)
    time.sleep(0.03)
    pydirectinput.keyUp(pass_key)
    pydirectinput.keyUp(long_pass_key)
    pydirectinput.keyUp('e')
    for d in directs:
        pydirectinput.keyUp(d, _pause=False)


def danqi_zongbai(directA, is_right=True):
    #氮气钟摆过人
    if is_right:
        directB = (directA+1) % 8
        directA = (directA-1) % 8
    else:
        directB = (directA-1) % 8
        directA = (directA+1) % 8
    pydirectinput.keyDown('q')
    direct_press(directA, 0.17)
    pydirectinput.keyUp('q')
    time.sleep(0.08)
    pydirectinput.keyDown('e')
    direct_press(directB, 0.6)
    pydirectinput.keyUp('e')
    return directB


# 45°
def Croquetas(directA, is_right=True):
    """
    油炸丸子
    """
    if is_right:
        direct = (directA + 2) % 8
    else:
        direct = (directA - 2) % 8
    pydirectinput.keyDown('shift', _pause=False)
    pydirectinput.keyDown('q')
    keys = direct_map[direct]
    time.sleep(0.08)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.7)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('q')
    pydirectinput.keyUp('shift', _pause=False)
    print('keys', keys)
    return directA


def bull_tail(directA, is_right=True):
    # 是否正对的方向
    # 牛尾巴 @PASS
    is_odd = directA % 2 == 0
    delta_t = 0.034
    if is_right:
        direct1 = (directA - 2) % 8
        direct2 = (direct1 - 2) % 8
        direct3 = (direct2 - 2) % 8
    else:
        direct1 = (directA + 2) % 8
        direct2 = (direct1 + 2) % 8
        direct3 = (direct2 + 2) % 8
    if is_odd:
        d_key1 = direct_map[direct1][0]
        d_key2 = direct_map[direct2][0]
        d_key3 = direct_map[direct3][0]
        pydirectinput.keyDown('shift', _pause=False)
        time.sleep(0.03)
        pydirectinput.keyDown(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key3, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key3, _pause=False)
        time.sleep(0.05)
        pydirectinput.keyUp('shift', _pause=False)
        print(d_key1,'|', d_key2,'|', d_key3)
        print(direct1, direct2, direct3)
    else:
        if is_right:
            d_key1 = direct_map[(direct1+1) % 8][0]
            d_key2 = direct_map[(direct1-1) % 8][0]
            d_key3 = direct_map[(direct2-1) % 8][0]
            d_key4 = direct_map[(direct3-1) % 8][0]
        else:
            d_key1 = direct_map[(direct1-1) % 8][0]
            d_key2 = direct_map[(direct1+1) % 8][0]
            d_key3 = direct_map[(direct2+1) % 8][0]
            d_key4 = direct_map[(direct3+1) % 8][0]
        pydirectinput.keyDown('shift', _pause=False)
        time.sleep(0.03)
        pydirectinput.keyDown(d_key1, _pause=False)
        pydirectinput.keyDown(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key3, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key4, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key3, _pause=False)
        pydirectinput.keyUp(d_key4, _pause=False)
        time.sleep(0.05)
        pydirectinput.keyUp('shift', _pause=False)
        print(d_key1,'|', d_key2,'|', d_key3,'|', d_key4)
        print(direct1, direct2, direct3)
    if is_right:
        return (directA + 1) % 8
    else:
        return (directA - 1) % 8



def meixi_tail(directA, is_right=True):
    # 是否正对的方向
    is_odd = directA % 2 == 0
    delta_t = 0.03
    if is_right:
        direct1 = (directA - 2) % 8
        direct2 = (direct1 - 2) % 8
        direct3 = (direct2 - 2) % 8
    else:
        direct1 = (directA + 2) % 8
        direct2 = (direct1 + 2) % 8
        direct3 = (direct2 + 2) % 8
    if is_odd:
        d_key1 = direct_map[direct1][0]
        d_key2 = direct_map[direct2][0]
        d_key3 = direct_map[direct3][0]
        pydirectinput.keyDown('shift', _pause=False)
        pydirectinput.keyDown('q')
        time.sleep(0.03)
        pydirectinput.keyDown(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key3, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key3, _pause=False)
        time.sleep(0.05)
        pydirectinput.keyUp('shift', _pause=False)
        pydirectinput.keyUp('q')
        #print(d_key1, d_key2, d_key3)
    else:
        if is_right:
            d_key1 = direct_map[(direct1+1) % 8][0]
            d_key2 = direct_map[(direct1-1) % 8][0]
            d_key3 = direct_map[(direct2-1) % 8][0]
            d_key4 = direct_map[(direct3-1) % 8][0]
        else:
            d_key1 = direct_map[(direct1-1) % 8][0]
            d_key2 = direct_map[(direct1+1) % 8][0]
            d_key3 = direct_map[(direct2+1) % 8][0]
            d_key4 = direct_map[(direct3+1) % 8][0]
        pydirectinput.keyDown('shift', _pause=False)
        pydirectinput.keyDown('q')
        time.sleep(0.03)
        pydirectinput.keyDown(d_key1, _pause=False)
        pydirectinput.keyDown(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key1, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key3, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key2, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyDown(d_key4, _pause=False)
        time.sleep(delta_t)
        pydirectinput.keyUp(d_key3, _pause=False)
        pydirectinput.keyUp(d_key4, _pause=False)
        time.sleep(0.05)
        pydirectinput.keyUp('shift', _pause=False)
        pydirectinput.keyUp('q')
        #print(d_key1, d_key2, d_key3, d_key4)
        #print(direct1, direct2, direct3)


def bolaxi_turn(directA, is_right=True):
    if is_right:
        directA = (directA - 2) % 8
        directB = (directA + 4) % 8
    else:
        directA = (directA + 2) % 8
        directB = (directA - 4) % 8
    pydirectinput.keyDown('shift')
    pydirectinput.keyDown('q')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')
    pydirectinput.keyUp('q')
# ex麦吉德转身


def ex_maijidi_turn(directA, is_right=True):
    pydirectinput.keyDown('q')
    directA = (directA + 4) % 8
    if is_right:
        directB = (directA + 2) % 8
    else:
        directB = (directA - 2) % 8

    pydirectinput.keyDown('shift')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')
    pydirectinput.keyUp('q')
    print('move ', direct_func[directA].__name__,
          direct_func[directB].__name__)


def ex_short_bull_tail(o_directA, is_right=True):
    # 大幅度短牛尾吧 @PASS
    pydirectinput.keyDown('s')
    directA = (o_directA + 4) % 8
    if is_right:
        directB = (directA - 2) % 8
    else:
        directB = (directA + 2) % 8

    pydirectinput.keyDown('shift')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')
    pydirectinput.keyUp('s')
    print('move ', direct_func[directA].__name__,
          direct_func[directB].__name__)
    if is_right:
        return (o_directA + 1) % 8
    else:
        return (o_directA - 1) % 8


def short_bull_tail(o_directA, is_right=True):
    # 短牛尾吧 @PASS
    directA = (o_directA + 4) % 8
    if is_right:
        directB = (directA - 2) % 8
    else:
        directB = (directA + 2) % 8
    pydirectinput.keyDown('shift')
    direct_func[directA]()
    time.sleep(0.03)
    direct_func[directB]()
    pydirectinput.keyUp('shift')
    print('move ', direct_func[directA].__name__,
          direct_func[directB].__name__)
    if is_right:
        return (o_directA + 1) % 8
    else:
        return (o_directA - 1) % 8

# 十字弓弦 c + 反方向假射 （侧方往进攻方向跑）

# 马赛回旋


def boll_roll_laqiu(o_directA, is_right=True, is_withQ=True):
    if is_right:
        directA = (o_directA + 2) % 8
    else:
        directA = (o_directA - 2) % 8
    keys = direct_map[directA]
    if is_withQ:
        pydirectinput.keyDown('Q')
        time.sleep(0.02)
    pydirectinput.keyDown('shift', _pause=False)
    time.sleep(0.02)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.46)  # 0.58
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    if is_withQ:
        pydirectinput.keyUp('Q')
    pydirectinput.keyUp('shift', _pause=False)
    time.sleep(0.12)
    return o_directA

def stop_and_forward(directA):
    #侧身停球，继续前进，适合在边路或者肋部突破使用 @PASS
    directB = (directA + 4) % 8
    keys = direct_map[directB]
    pydirectinput.keyDown('shift', _pause=False)
    pydirectinput.keyDown('C')
    time.sleep(0.03)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.03)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    time.sleep(0.03)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.03)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    time.sleep(0.01)
    pydirectinput.keyUp('shift', _pause=False)
    pydirectinput.keyUp('C')
    keys = direct_map[directA]
    pydirectinput.keyDown('s')
    pydirectinput.keyDown('q')
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    pydirectinput.keyDown('e')
    time.sleep(0.5)
    pydirectinput.keyUp('e')
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('s')
    pydirectinput.keyUp('q')
    return directA


def marseille_slalom(o_directA, is_right=True):
    #马赛回旋 @PASS
    directA = (o_directA + 4) % 8
    if not is_right:
        directB = (directA + 2) % 8
        directC = (directB + 2) % 8
    else:
        directB = (directA - 2) % 8
        directC = (directB - 2) % 8
    pydirectinput.keyDown('shift')
    direct_func[directA]()
    # time.sleep(0.03)
    direct_func[directB]()
    # time.sleep(0.03)
    direct_func[directC]()
    pydirectinput.keyUp('shift')
    if is_right:
        return (o_directA + 1) % 8
    else:
        return (o_directA - 1) % 8

    #print('move ', direct_func[directA].__name__,
    #      direct_func[directB].__name__, direct_func[directC].__name__)


def ec_move(direct, delta_time=0.3):
    pydirectinput.keyDown('e')
    pydirectinput.keyDown('c')
    keys = direct_map[direct]
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(delta_time)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('e')
    pydirectinput.keyUp('c')


"""
组合花式：
    - shift横拉 [此时再次检测球员位置信息,根据最新位置来判断接下来的花式衔接]
        - 氮气加速，方向：向前，左前，右前
        - 如果前方都有人的话，则可以选择EC强移后拉，再检测球员位置信息
            - 如果前方
    - shift + 后：
        - 后前 ： 彩虹过人
        - 后左，后右：半牛尾巴
        - 后左前，后右前：马赛回旋
        - 后后：随机左右转身
    - Z + 后拉球
        - none : 后拉移动
        - 接方向
    - 假射停球
        - 油炸丸子
        - V字拉球 

单刀近角度爆射，方向近门柱，力度2~2.5格力量条 ref: https://www.bilibili.com/video/BV1RL4y1F77u/
"""


def comb_ball_roll(directB, target_directs, screen_cap, to_left, is_left_ballroll):
    """
    组合ball roll花式
    """
    keys = direct_map[directB]
    pydirectinput.keyDown('shift', _pause=False)
    time.sleep(0.02)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    time.sleep(0.47)  # 0.58
    # 检测ball位置，捕捉img，重新计算
    safe_spaces, s_img, timestamp, minimap_img, ball_pos = screen_cap.update_safe_space(
        to_left)
    for direct in target_directs:
        next_direct = direct
        if safe_spaces[direct][0] > 50.0:
            break
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    r = random.random()
    if r < 0.99950333:
        #next_direct = target_directs[0]
        r = random.random()
        if r < 0.5:
            next_direct = target_directs[0]
        ball_roll_rush(next_direct)
        # for r in safe_spaces:
        #    print(r)
        return [PosLog(minimap_img, ball_pos, s_img, timestamp, 'qe', next_direct, next_direct)]
    elif r < 0.9666:
        # 后EC拉球
        pydirectinput.keyUp('shift', _pause=False)
        time.sleep(0.04)
        next_direct = (target_directs[0]+4) % 8
        ec_move(next_direct, delta_time=0.23)
        time.sleep(0.01)
        ec_move_poslog = PosLog(
            minimap_img, ball_pos, s_img, timestamp, 'ec', next_direct, target_directs[0])
        # 检测ball位置，捕捉img，重新计算
        safe_spaces, s_img, timestamp, minimap_img, ball_pos = screen_cap.update_safe_space(
            to_left)
        if is_left_ballroll:
            next_direct = (target_directs[0]-1) % 8
        else:
            next_direct = (target_directs[0]+1) % 8
        next_direct = target_directs[0]
        forward_keqiu(next_direct, True)
        keqiu_poslog = PosLog(minimap_img, ball_pos, s_img,
                              timestamp, 'fwd_keqiu', next_direct, target_directs[0])
        #bull_tail(next_direct, True)
        #keqiu_poslog = PosLog(minimap_img, ball_pos, s_img, timestamp, 'bull_tail', (next_direct+1)%8 )
        return [ec_move_poslog, keqiu_poslog]
        #next_direct = (directB+4)%8
        # else:
        #    next_direct = (target_directs[0]+2)%8
        # time.sleep(0.02)
        #keys = direct_map[next_direct]
        # for key in keys:
        #    pydirectinput.keyDown(key, _pause=False)
        # time.sleep(0.03)
        # for key in keys:
        #    pydirectinput.keyUp(key, _pause=False)
        #pydirectinput.keyUp('shift', _pause=False)
        # return PosLog(minimap_img, ball_pos, s_img, timestamp, 'keqiu', next_direct)
    else:
        pydirectinput.keyUp('shift', _pause=False)
        time.sleep(0.14)
        if is_left_ballroll:
            next_direct = (target_directs[0]-1) % 8
            marseille_slalom(next_direct, True)
        else:
            next_direct = (target_directs[0]+1) % 8
            marseille_slalom(next_direct, True)
        #next_direct = directB
        return [PosLog(minimap_img, ball_pos, s_img, timestamp, 'marseille', next_direct, target_directs[0])]


def ball_roll_rush(directA, is_right=True):
    #短距离加速 @PASS
    if is_right:
        directA = (directA + 1) % 8
    else:
        directA = (directA - 1) % 8
    #短距离加速
    keys = direct_map[directA]
    pydirectinput.keyDown('q')
    pydirectinput.keyUp('shift', _pause=False)
    time.sleep(0.01)
    for key in keys:
        pydirectinput.keyDown(key, _pause=False)
    pydirectinput.keyDown('e')
    time.sleep(0.01)
    pydirectinput.keyUp('q')
    time.sleep(0.8)
    for key in keys:
        pydirectinput.keyUp(key, _pause=False)
    pydirectinput.keyUp('e')
    return directA

def comb_keiqu(direct):
    """
    shift 前：
        - 前方无人，则接后，做前向磕球
        - 左前方有人，则

        e.g. 当前方向是2, 1方向10以内有人，则可以做麦基迪转身
            100.0
        100.0    8.3
     12.5          100.0
        14.7    100.0
            100.0
    """
    pass


def check_for_forward_keqiu(cur_direct, safe_spaces):
    left_dis = safe_spaces[(cur_direct-1) % 8][0]
    right_dis = safe_spaces[(cur_direct+1) % 8][0]
    cur_dis = safe_spaces[cur_direct][0]
    if left_dis > 15 and right_dis > 15 and cur_dis > 80:
        forward_keqiu(cur_direct, True)
        return 'fwd_keqiu', cur_direct, None, None
    return None


def check_for_maijidi(cur_direct, safe_spaces):
    left_dis = safe_spaces[(cur_direct-1) % 8][0]
    right_dis = safe_spaces[(cur_direct+1) % 8][0]
    left_direct = (cur_direct-2) % 8
    cur_dis = safe_spaces[cur_direct][0]
    if left_dis <= 11:
        if cur_dis > 80 and safe_spaces[left_direct][0] > 80:
            # 可以做left_direct的麦基迪
            maijidi_turn(cur_direct, False)
            return 'majidi', left_direct, None, None
    right_direct = (cur_direct+2) % 8
    if right_dis <= 11:
        if cur_dis > 80 and safe_spaces[right_direct][0] > 80:
            # 可以做left_direct的麦基迪
            maijidi_turn(cur_direct, True)
            return 'majidi', right_direct, None, None
    return None


def check_ballroll_space(target_direct, safe_spaces):
    left_direct = (target_direct - 2) % 8
    if safe_spaces[left_direct][0] <= 14:
        is_left_space = False
        print('safe_spaces[left_direct][0] <= 14', left_direct)
    else:
        is_left_space = True
    right_direct = (target_direct + 2) % 8
    if safe_spaces[right_direct][0] <= 14:
        is_right_space = False
        print('safe_spaces[right_direct][0] <= 14', right_direct)
    else:
        is_right_space = True
    if is_right_space and is_left_space:
        # 继续检查左右2边的空间
        left_up_direct = (target_direct - 1) % 8
        if safe_spaces[left_up_direct][0] <= 14:
            is_left_space = False
            print('safe_spaces[left_up_direct][0] <= 14', left_up_direct)
            return right_direct
        right_up_direct = (target_direct + 1) % 8
        if safe_spaces[right_up_direct][0] <= 14:
            is_right_space = False
            print('safe_spaces[right_up_direct][0] <= 14', right_up_direct)
            return left_direct
        return right_direct
    else:
        if is_left_space:
            return left_direct
        else:
            return right_direct


def ballpos2direct(ball_pos, cur_direct):
    fix_direct = cur_direct
    if ball_pos[0] > 180:
        is_left = False
        # angel绝对值越小，越正向面对球门
        angel = (ball_pos[1]-100) / (360 - ball_pos[0] + 1)
    else:
        is_left = True
        angel = (ball_pos[1]-100) / (ball_pos[0] + 1)
    # if ball_pos:
    """
    if angel > 1.9:
        if is_left:
            fix_direct = 7
        else:
            fix_direct = 1
    elif angel < -1.9:
        if is_left:
            fix_direct = 5
        else:
            fix_direct = 3
    """
    print('angel', angel, ball_pos)
    return fix_direct


def smart_decay_skill_move(cur_direct, target_direct, safe_spaces, screen_cap, to_left, pos_log):
    poslogs = []
    time.sleep(0.08)
    # 检测ball位置，捕捉img，重新计算
    poslogs.append(PosLog(
        pos_log[0], pos_log[1], pos_log[2], pos_log[3], 'decay', 'None', cur_direct))
    safe_spaces, s_img, timestamp, minimap_img, ball_pos = screen_cap.update_safe_space(
        to_left)
    sorted_safe_spaces = sort_direct(
        cur_direct, safe_spaces, ball_pos, is_to_left=to_left)
    for safe_distance, opponent_points, opponent_centor, score, target_direct in sorted_safe_spaces:
        delta = (8+target_direct-cur_direct) % 8
        if delta != 0:
            continue
        if delta > 4:
            delta = 8 - delta
        if (cur_direct + delta) % 8 == target_direct:
            is_right = True
        else:
            is_right = False
        t = 'None'
        #s_img = None
        #next_direct = None
        r = random.random()
        if delta == 0:
            if safe_distance < 80:
                continue
            if r < 0.5:
                forward_keqiu(target_direct, True)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'fwd_keqiu', target_direct, cur_direct))
            elif r < 0.75:
                marseille_slalom(target_direct, True)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'marsaiL', target_direct, cur_direct))
            else:
                marseille_slalom(target_direct, False)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'marsaiR', target_direct, cur_direct))
        elif delta == 1 or delta == 7:
            if safe_distance < 42:
                continue
            if r < 0.5:
                bull_tail(cur_direct, is_right)  # 牛尾巴
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'bull_tail', target_direct, cur_direct))
            else:
                meixi_tail(cur_direct, is_right)  # 梅西沉肩
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'meixi_tail', target_direct, cur_direct))
        elif delta == 2 or delta == 6:
            if safe_distance < 42:
                continue
            if r < 0.5:
                bolaxi_turn(cur_direct, is_right)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'bolaxi_turn', target_direct, cur_direct))
            else:
                maijidi_turn(cur_direct, is_right)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'maijidi_turn', target_direct, cur_direct))
        elif delta == 4:
            if safe_distance < 42:
                continue
            if r < 0.5:
                tritouch_turn_around(cur_direct, True)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'tritouchR', target_direct, cur_direct))
            else:
                tritouch_turn_around(cur_direct, False)
                poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                               timestamp, 'tritouchL', target_direct, cur_direct))
    if len(poslogs) == 1:
        forward_keqiu(cur_direct, True)
        poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                timestamp, 'fwd_keqiu2', cur_direct, cur_direct))
    print(poslogs[1].skill, poslogs[1].direct)
    return poslogs


def smart_fakeshoot(cur_direct, target_direct, safe_spaces, screen_cap, to_left, pos_log):
    poslogs = []
    fake_shoot_stop()
    fix_direct = ballpos2direct(pos_log[1], cur_direct)
    time.sleep(0.064)
    # 检测ball位置，捕捉img，重新计算
    safe_spaces, s_img, timestamp, minimap_img, ball_pos = screen_cap.update_safe_space(
        to_left)
    marseille_slalom(fix_direct, True)
    poslogs.append(PosLog(
        pos_log[0], pos_log[1], pos_log[2], pos_log[3], 'fakeshoot', 'None', cur_direct))
    poslogs.append(PosLog(minimap_img, ball_pos, s_img,
                   timestamp, 'marsaiL', fix_direct, fix_direct))
    print('marsai', fix_direct)
    # forward_keqiu(fix_direct)
    #print('fwd kqiu', fix_direct)
    return poslogs


def smart_ballroll(cur_direct, target_direct, safe_spaces, screen_cap, to_left, pos_log):
    # 检查左右两边哪边适合ballroll
    poslogs = []
    direct = check_ballroll_space(target_direct, safe_spaces)
    if (target_direct+2) % 8 == direct:
        next_pos_log = comb_ball_roll(direct, [target_direct, (
            target_direct-1) % 8, (target_direct+1) % 8, (target_direct-2) % 8, direct], screen_cap, to_left, False)
        t = 'ball_rollR'
        poslogs.append(PosLog(
            pos_log[0], pos_log[1], pos_log[2], pos_log[3], 'ballroll', direct, cur_direct))
        poslogs.extend(next_pos_log)
    else:
        next_pos_log = comb_ball_roll((target_direct-2) % 8, [target_direct, (
            target_direct-1) % 8, (target_direct+1) % 8, direct, (target_direct-2) % 8], screen_cap, to_left, True)
        t = 'ball_rollL'
        poslogs.append(PosLog(
            pos_log[0], pos_log[1], pos_log[2], pos_log[3], 'ballroll', direct, cur_direct))
        poslogs.extend(next_pos_log)
    return poslogs


def smart_skill_move(cur_direct, target_direct_list, safe_spaces, screen_cap, to_left, pos_log):
    for safe_distance, opponent_points, opponent_centor, score, target_direct in target_direct_list:
        delta = (8+target_direct-cur_direct) % 8
        if delta != 0:
            continue
        if delta > 4:
            delta = 8 - delta
        if (cur_direct + delta) % 8 == target_direct:
            is_right = True
        else:
            is_right = False
        t = 'None'
        s_img = None
        next_direct = None
        poslogs = []
        if delta == 0:
            #poslogs = smart_ballroll(cur_direct, target_direct, safe_spaces, screen_cap, to_left, pos_log)
            #poslogs = smart_fakeshoot(cur_direct ,target_direct, safe_spaces, screen_cap, to_left, pos_log)
            poslogs = smart_decay_skill_move(
                cur_direct, target_direct, safe_spaces, screen_cap, to_left, pos_log)
    return poslogs

def smart_bulltail(cur_direct, target_direct_list, safe_spaces):
    # safe_distance(安全距离), opponent_points（对手点数）, opponent_centor（对手位置中心）, score, 方向
    r_target_direct = -1
    for safe_distance, opponent_points, opponent_centor, score, target_direct in target_direct_list:
        delta = (8+target_direct-cur_direct) % 8
        if delta ==1:
            is_right = True
            bull_tail(cur_direct, is_right)
            r_target_direct = target_direct
            break
        elif delta ==7:
            is_right = False
            bull_tail(cur_direct, is_right)
            r_target_direct = target_direct
            break
        else:
            continue
    return target_direct

def smart_skill_move_org(cur_direct, target_direct_list, safe_spaces, screen_cap, to_left):
    # safe_distance(安全距离), opponent_points（对手点数）, opponent_centor（对手位置中心）, score, 方向
    for safe_distance, opponent_points, opponent_centor, score, target_direct in target_direct_list:
        delta = (8+target_direct-cur_direct) % 8
        if delta != 0:
            continue
        if delta > 4:
            delta = 8 - delta
        if (cur_direct + delta) % 8 == target_direct:
            is_right = True
        else:
            is_right = False
        t = 'None'
        s_img = None
        next_direct = None
        if delta == 0:
            # 检查前方是否可以通行
            result = check_for_forward_keqiu(cur_direct, safe_spaces)
            if result is not None:
                return result
            result = check_for_maijidi(cur_direct, safe_spaces)
            if result is not None:
                return result

            left_direct = (target_direct - 2) % 8
            if safe_spaces[left_direct][0] <= 13:
                is_left_space = False
            else:
                is_left_space = True
            right_direct = (target_direct + 2) % 8
            if safe_spaces[right_direct][0] <= 13:
                is_right_space = False
            else:
                is_right_space = True
            # if not is_left_space and not is_right_space:
            #    continue
            if is_right_space:
                s_img, next_direct = comb_ball_roll(right_direct, [target_direct, (
                    target_direct-1) % 8, (target_direct+1) % 8, right_direct, left_direct], screen_cap, to_left)
                t = 'ball_rollR'
            else:
                s_img, next_direct = comb_ball_roll(left_direct, [target_direct, (
                    target_direct-1) % 8, (target_direct+1) % 8, left_direct, right_direct], screen_cap, to_left)
                t = 'ball_rollL'

        elif delta == 1:  # 45°变相
            # bull_tail(cur_direct, is_right) #牛尾巴
            # 检查侧方是否有人，没人的话，可以ball roll氮气加速

            # meixi_tail(cur_direct, is_right)  # 牛尾巴
            #ex_short_bull_tail(cur_direct, is_right)
            #q_fake_shoot(cur_direct, target_direct)
            t = 'bull_tail'
        elif delta == 2:
            #maijidi_turn(cur_direct, True)
            if safe_distance <= 40:
                continue
            bolaxi_turn(cur_direct, True)
            # time.sleep(0.30)
            # if valid_direct_set[target_direct] <= 0:
            #    forward_keqiu((cur_direct+2)%8, True)
            #t = 'maijidi_turn'
            t = 'balaxi_turn'
        elif delta == 3:
            fake_shoot(cur_direct, target_direct)
            t = 'fake_shoot'
        elif delta == 4:
            if safe_distance <= 40:
                continue
            # 检查能否通行
            tritouch_turn_around(cur_direct)
            t = 'tritouch_turn_around'
        print('skill move cur_direct', cur_direct, 'target',
              target_direct, 'valid', t, 'next', next_direct)
        return t, next_direct, s_img, next_direct
