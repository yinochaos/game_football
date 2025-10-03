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

# ref : https://learn.microsoft.com/en-us/windows/win32/inputdev/virtual-key-codes
system_keys = {
    "shift": win32con.MOD_SHIFT,
    "control": win32con.MOD_CONTROL,
    "ctrl": win32con.MOD_CONTROL,
    "alt": win32con.MOD_ALT,
    "win": win32con.MOD_WIN,
    # "capslock" : win32con.
    "up": win32con.VK_UP,
    "down": win32con.VK_DOWN, "left": win32con.VK_LEFT,
    "right": win32con.VK_RIGHT, "pgup": win32con.VK_PRIOR,
    "pgdown": win32con.VK_NEXT, "home": win32con.VK_HOME,
    "end": win32con.VK_END, "insert": win32con.VK_INSERT,
    "enter": win32con.VK_RETURN, "return": win32con.VK_RETURN,
    "tab": win32con.VK_TAB, "space": win32con.VK_SPACE,
    "backspace": win32con.VK_BACK, "delete": win32con.VK_DELETE,
    "del": win32con.VK_DELETE, "apps": win32con.VK_APPS,
    "popup": win32con.VK_APPS, "escape": win32con.VK_ESCAPE,
    "npmul": win32con.VK_MULTIPLY, "npadd": win32con.VK_ADD,
    "npsep": win32con.VK_SEPARATOR, "npsub": win32con.VK_SUBTRACT,
    "npdec": win32con.VK_DECIMAL, "npdiv": win32con.VK_DIVIDE,
    "np0": win32con.VK_NUMPAD0, "numpad0": win32con.VK_NUMPAD0,
    "np1": win32con.VK_NUMPAD1, "numpad1": win32con.VK_NUMPAD1,
    "np2": win32con.VK_NUMPAD2, "numpad2": win32con.VK_NUMPAD2,
    "np3": win32con.VK_NUMPAD3, "numpad3": win32con.VK_NUMPAD3,
    "np4": win32con.VK_NUMPAD4, "numpad4": win32con.VK_NUMPAD4,
    "np5": win32con.VK_NUMPAD5, "numpad5": win32con.VK_NUMPAD5,
    "np6": win32con.VK_NUMPAD6, "numpad6": win32con.VK_NUMPAD6,
    "np7": win32con.VK_NUMPAD7, "numpad7": win32con.VK_NUMPAD7,
    "np8": win32con.VK_NUMPAD8, "numpad8": win32con.VK_NUMPAD8,
    "np9": win32con.VK_NUMPAD9, "numpad9": win32con.VK_NUMPAD9,
    "f1": win32con.VK_F1, "f2": win32con.VK_F2, "f3": win32con.VK_F3,
    "f4": win32con.VK_F4, "f5": win32con.VK_F5, "f6": win32con.VK_F6,
    "f7": win32con.VK_F7, "f8": win32con.VK_F8, "f9": win32con.VK_F9,
    "f10": win32con.VK_F10, "f11": win32con.VK_F11, "f12": win32con.VK_F12,
    "f13": win32con.VK_F13, "f14": win32con.VK_F14, "f15": win32con.VK_F15,
    "f16": win32con.VK_F16, "f17": win32con.VK_F17, "f18": win32con.VK_F18,
    "f19": win32con.VK_F19, "f20": win32con.VK_F20, "f21": win32con.VK_F21,
    "f22": win32con.VK_F22, "f23": win32con.VK_F23, "f24": win32con.VK_F24
}

vitual_keymap = {
    '0': 0x30,
    '1': 0x31,
    '2': 0x32,
    '3': 0x33,
    '4': 0x34,
    '5': 0x35,
    '6': 0x36,
    '7': 0x37,
    '8': 0x38,
    '9': 0x39,
    'A': 0x41,
    'B': 0x42,
    'C': 0x43,
    'D': 0x44,
    'E': 0x45,
    'F': 0x46,
    'G': 0x47,
    'H': 0x48,
    'I': 0x49,
    'J': 0x4A,
    'K': 0x4B,
    'L': 0x4C,
    'M': 0x4D,
    'N': 0x4E,
    'O': 0x4F,
    'P': 0x50,
    'Q': 0x51,
    'R': 0x52,
    'S': 0x53,
    'T': 0x54,
    'U': 0x55,
    'V': 0x56,
    'W': 0x57,
    'X': 0x58,
    'Y': 0x59,
    'Z': 0x5A
}

winmm = ctypes.WinDLL('winmm')
#           Y=0-9               10-19            20-29            30-39            40-49              50-59            60-69            70-79
time_pos = [[(0.20, 0.205, 0.16),(0.205,0.21,0.20),(0.20,0.20,0.22),(0.20,0.20,0.16),(0.20, 0.22, 0.16),(0.22,0.23,0.20),(0.20,0.20,0.22),(0.20,0.20,0.16)],  #X=0-9
            [(0.205, 0.21, 0.16),(0.21,0.215,0.20),(0.20,0.20,0.22),(0.20,0.20,0.16),(0.20, 0.22, 0.16),(0.22,0.23,0.20),(0.20,0.20,0.22),(0.20,0.20,0.16)],  #X=10-19
            [(0.21, 0.215, 0.16),(0.215,0.22,0.20),(0.22,0.223,0.22),(0.223,0.226,0.16),(0.226, 0.229, 0.16),(0.229,0.231,0.20),(0.231,0.234,0.22),(0.25,0.26,0.16)],  #X=20-29
            [(0.215, 0.22, 0.16),(0.22,0.223,0.20),(0.223,0.226,0.22),(0.226,0.229,0.16),(0.226, 0.229, 0.16),(0.231,0.234,0.20),(0.234,0.237,0.22),(0.25,0.26,0.16)],  #X=30-39
            [(0.224, 0.227, 0.16),(0.227,0.23,0.20),(0.23,0.233,0.22),(0.233,0.236,0.16),(0.236, 0.239, 0.16),(0.239,0.242,0.20),(0.242,0.245,0.22),(0.245,0.248,0.16)],  #X=40-49
            [(0.227, 0.23, 0.16),(0.23,0.233,0.20),(0.233,0.236,0.22),(0.236,0.239,0.16),(0.239, 0.242, 0.16),(0.242,0.245,0.20),(0.245,0.248,0.22),(0.248,0.252,0.16)],  #X=50-59
            [(0.232, 0.235, 0.16),(0.235,0.238,0.20),(0.238,0.241,0.22),(0.241,0.244,0.16),(0.244, 0.247, 0.16),(0.246,0.250,0.20),(0.25,0.255,0.22),(0.255,0.260,0.16)],  #X=60-69
            [(0.234, 0.237, 0.16),(0.237,0.240,0.20),(0.24,0.243,0.22),(0.243,0.246,0.16),(0.246, 0.249, 0.16),(0.250,0.254,0.20),(0.255,0.260,0.22),(0.260,0.265,0.16)],  #X=70-79
            [(0.237, 0.241, 0.16),(0.241,0.244,0.20),(0.244,0.247,0.22),(0.25,0.253,0.16),(0.266, 0.270, 0.16),(0.270,0.273,0.20),(0.273,0.278,0.22),(0.278,0.283,0.16)],  #X=80-89
            [(0.241, 0.244,0.16),(0.244,0.247,0.20),(0.247,0.25,0.22),(0.253,0.256,0.16),(0.270, 0.274,0.16),(0.274,0.277,0.20),(0.277,0.28,0.22),(0.283,0.288,0.16)],  #X=90-99
            [(0.26, 0.263, 0.16),(0.263,0.266,0.20),(0.266,0.269,0.22),(0.269,0.272,0.16),(0.272, 0.275, 0.16),(0.275,0.278,0.20),(0.285,0.289,0.22),(0.29,0.295,0.16)],  #X=100-109
            [(0.263, 0.266, 0.16),(0.266,0.269,0.20),(0.269,0.272,0.22),(0.272,0.275,0.16),(0.275, 0.278, 0.16),(0.278,0.281,0.20),(0.285,0.289,0.22),(0.29,0.295,0.16)],  #X=110-119
            [(0.266, 0.269,0.16),(0.269,0.272,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16),(0.27, 0.285,0.16),(0.275,0.29,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16)], #X=120-129
            [(0.269, 0.272,0.16),(0.272,0.275,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16),(0.27, 0.285,0.16),(0.275,0.29,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16)], #X=130-139
            [(0.27, 0.285,0.16),(0.275,0.29,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16),(0.27, 0.285,0.16),(0.275,0.29,0.20),(0.287,0.294,0.22),(0.295,0.305,0.16)]] #X=140-149

def compute_shoot_time(dis_x, dis_y, angel=0):
    x_i = int(dis_x/10)
    y_i = int(dis_y/10)
    delta_x = dis_x - x_i*10
    delta_y = dis_y - y_i*10
    delta_dis = math.sqrt(delta_x*delta_x+delta_y*delta_y)
    if x_i == 15:
        x_i = 14
        delta_x = 19
    if x_i >= 15 or y_i >= 8:
        print('fail', dis_x, dis_y, x_i,y_i)
        return None
    time_cost = time_pos[x_i][y_i]
    #print(time_cost, 'pos', dis_x,dis_y, 'index', x_i,y_i,'delta',delta_x,delta_y,delta_dis)
    return time_cost[0] + (time_cost[1]-time_cost[0])*delta_dis/10.0, time_cost[2]*1.1, time_cost, x_i, y_i

def dd_wshoot_end(start, dis_x, dis_y, angel, dis):
    min_time = 0.20
    max_time = 0.275
    min_dis = 40
    max_dis = 165
    delta_time_org = min_time + (max_time-min_time)*(dis-min_dis)/(max_dis-min_dis)
    delta_time = delta_time_org+start-time.perf_counter()
    if delta_time > 0.001:
        winmm.timeBeginPeriod(1)
        time.sleep(delta_time)
        winmm.timeEndPeriod(1)
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    winmm.timeBeginPeriod(1)
    time.sleep(0.028)
    winmm.timeEndPeriod(1)
    # times.append(time.perf_counter())
    pydirectinput.keyDown('a')
    winmm.timeBeginPeriod(1)
    time.sleep(0.028)
    winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a')
    print('wdd shoot, delttime', int(delta_time_org*10000)/10.0)
    return None


def wshoot_end(start, dis_x, dis_y, angel, dis):
    #min_time = 0.20
    #max_time = 0.30
    #min_dis = 40
    #max_dis = 165
    #delta_time = min_time + (max_time-min_time)*(dis-min_dis)/(max_dis-min_dis)
    delta_time_org, direct_time, cost_time, x_i, y_i = compute_shoot_time(dis_x, dis_y, angel)
    delta_time = delta_time_org+start-time.perf_counter()
    if delta_time > 0.001:
        winmm.timeBeginPeriod(1)
        time.sleep(delta_time)
        winmm.timeEndPeriod(1)
    end = time.perf_counter()
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    print('index', x_i,y_i, 'wshoot time:', str(int((end-start)*10000)/10.0), 'pos', dis_x, dis_y , 'delttime', int(delta_time_org*10000)/10.0, ' ')
    return None

def wshoot_far_end_direct(start, dis_x, dis_y, angel, dis):
    tmp_angel = angel
    if dis_x <= dis_y + 12:
        tmp_angel = - angel
    if tmp_angel < 0:
        direct_key = 'up'
    else:
        direct_key = 'down'
    pydirectinput.keyDown('c')
    delta_time_org, direct_time, cost_time,x_i,y_i = compute_shoot_time(dis_x, dis_y)
    start_direct = time.perf_counter()
    pydirectinput.keyDown(direct_key, _pause=False)
    
    delta_time = delta_time_org+start-time.perf_counter()
    if delta_time > 0.001:
        winmm.timeBeginPeriod(1)
        time.sleep(delta_time)
        winmm.timeEndPeriod(1)
    end = time.perf_counter()
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    pydirectinput.keyUp('c')
    
    #time.sleep(direct_time)
    pydirectinput.keyUp(direct_key, _pause=False)
    #print('del detect :', start_direct-start)
    log = "index %d,%d pos %d,%d Fshoot t:%.1f delt:%.1f"%(x_i,y_i, dis_x, dis_y, (end-start)*1000, delta_time_org*1000)
    print('index', x_i,y_i, 'Fdshoot time:', str(int((end-start)*10000)/10.0), 'pos', dis_x, dis_y , 'delttime', int(delta_time_org*10000)/10.0, direct_key, int(direct_time*10000)/10.0)
    return log

def wshoot_far_end(start, dis_x, dis_y, angel, dis):
    pydirectinput.keyDown('c') 
    delta_time_org, direct_time, cost_time,x_i,y_i = compute_shoot_time(dis_x, dis_y)
    delta_time = delta_time_org+start-time.perf_counter()
    if delta_time > 0.001:
        winmm.timeBeginPeriod(1)
        time.sleep(delta_time)
        winmm.timeEndPeriod(1)
    end = time.perf_counter()
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    pydirectinput.keyUp('c')
    log = "index %d,%d pos %d,%d Fshoot t:%.1f delt:%.1f"%(x_i,y_i, dis_x, dis_y, (end-start)*1000, delta_time_org*1000)
    print('index', x_i,y_i, 'Fshoot time:', str(int((end-start)*10000)/10.0), 'pos', dis_x, dis_y , 'delttime', int(delta_time_org*10000)/10.0, ' ')
    return log

def wfake_shoot_end(start, dis_x, dis_y, angel, dis):
    pydirectinput.keyDown('x')
    time.sleep(0.03)
    pydirectinput.keyUp('x')
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    return None


def wec_shoot_end(start, dis_x, dis_y, angel, dis):
    pydirectinput.keyDown('e')
    pydirectinput.keyDown('c')
    time.sleep(0.03)
    pydirectinput.keyUp('e')
    pydirectinput.keyDown('c')
    pydirectinput.keyUp('w')
    pydirectinput.keyUp('a')
    return None


strategy_shoot_method = [
    wfake_shoot_end,
    dd_wshoot_end,
    wshoot_far_end_direct,
    wshoot_far_end_direct
]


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


"""
pos
x=0     x=20    x=40   x=60 
------------------------ y=40
                       |
-------- y=75          |
        |              |
        |              |
        |       *      |y=100
        |              |
        |              |
-------- y=125         |
                       |    
------------------------ y=160        
"""


def strategy_shoot(pos_x, pos_y, start_time, is_to_left=True, is_right_foot=True):
    """
    小禁区角的角度=25/20=1.5
    大禁区角的角度=40
    """
    if pos_x is None:
        angel = None
        dis = None
    else:
        angel = (100.0-pos_y)/pos_x
        pos_y = abs(pos_y-100)
        dis = math.sqrt(pos_x*pos_x+0.99*pos_y*pos_y)
    if pos_x is None:
        region_id = 0
    else:
        region_id = check_should_shoot(pos_x, pos_y, dis, angel)
    shoot_fn = strategy_shoot_method[region_id]
    ret = shoot_fn(start_time, pos_x, pos_y, angel, dis)
    return ret
    #print('call', shoot_fn.__name__,'dis', dis)

def zd_shoot(time):
    pydirectinput.keyDown('w')
    pydirectinput.keyDown('s')
    pydirectinput.keyDown('a')
    time.sleep(0.04)
    pydirectinput.keyUp('w')
    winmm.timeBeginPeriod(1)
    time.sleep(time-0.04)
    winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a')
    pydirectinput.keyUp('s')

def smart_shoot_bk(screen_cap, is_to_left=True, is_right_foot=True):
    """
    1) 近角度，暴射门 2~2.5 ，近门柱
    2) DD射门，更新检测当前位置信息，如果不适合射门，则转变为假射停球，油炸丸子往空挡位置走，再次更新射门角度，选择打门
    3) 禁区外ZD射门，更新检测当前位置信息，如果不适合射门，射门可以通过shift拉球来增加射门角度,再继续ZD
    """
    #pydirectinput.keyDown('w')
    pydirectinput.keyDown('s')
    pydirectinput.keyDown('a')
    #time.sleep(0.04)
    #pydirectinput.keyUp('w')
    begtime = time.perf_counter()
    #计算射门时间
    goal_keeper_pos = None
    try:
        minimap_img = screen_cap.getminimap()
        pos_x, pos_y = screen_cap.detect_ball_pos(minimap_img, is_to_left)
        #goal_keeper_pos = screen_cap.detect_goalkeeper_pos(
        #            minimap_img, is_to_left=is_to_left, is_self=False)
        if pos_x > 180:
            pos_x = 360-pos_x
        d_pos_y = abs(pos_y-100)
        dis = math.sqrt(pos_x*pos_x+0.98*d_pos_y*d_pos_y)
        if dis < 50:
            delta_time = 0.18
        elif dis > 130:
            delta_time = 0.30
        else:
            delta_time = 0.18 + 0.12*(dis-50)/80
    except:
        print('fail')
        return
    winmm.timeBeginPeriod(1)
    #time.sleep(delta_time-0.04-(time.perf_counter()-begtime))
    time.sleep(delta_time-(time.perf_counter()-begtime))
    winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a')
    pydirectinput.keyUp('s')
    print('ZD shoot time', delta_time,'ball pos', (pos_x, pos_y), 'keeper pos', goal_keeper_pos)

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

def smart_shoot(screen_cap, is_to_left=True, is_right_foot=True, direct=None):
    """
    1) 近角度，暴射门 2~2.5 ，近门柱
    2) DD射门，更新检测当前位置信息，如果不适合射门，则转变为假射停球，油炸丸子往空挡位置走，再次更新射门角度，选择打门
    3) 禁区外ZD射门，更新检测当前位置信息，如果不适合射门，射门可以通过shift拉球来增加射门角度,再继续ZD
    """
    pydirectinput.keyDown('a')
    begtime = time.perf_counter()
    #计算射门时间
    goal_keeper_pos_a = None
    goal_keeper_pos_b = None
    try:
        minimap_img = screen_cap.getminimap()
        pos_x, pos_y = screen_cap.detect_ball_pos(minimap_img, is_to_left)
        goal_keeper_pos_a = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
        #获取当前player的方向,是否是近角度
        pos_y_r = pos_y - 100
        if pos_x > 180:
            pos_x = 360-pos_x
        zd_direct, zd_time, cd_direct, cd_time = shoot_direct_get(direct, pos_x, pos_y_r, is_to_left, is_right_foot)
        #d_pos_y = abs(pos_y)
        #根据守门员占位来判断射门方式
        if goal_keeper_pos_a[1] > 100:
            # up direct
            shoot_direct = 0
        else:
            # down direct
            shoot_direct = 4
        if shoot_direct == zd_direct:
            delta_time  = zd_time
            shoot_key = 's'
        else:
            delta_time = cd_time
            shoot_key = 'c'
    except Exception as e:
        print('fail', e)
        time.sleep(0.07)
        pydirectinput.keyDown('x')
        time.sleep(0.08)
        pydirectinput.keyUp('x')
        time.sleep(0.07)
        pydirectinput.keyUp('a')
        return
    if shoot_key == 'c':
        time.sleep(0.05)
    else:
        time.sleep(0.001)
    try:
        goal_keeper_pos_b = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
    except:
        goal_keeper_pos_b = goal_keeper_pos_a
        #print('same')
    pydirectinput.keyDown(shoot_key)
    if shoot_direct == 0:
        direct_key = 'up'
    else:
        direct_key = 'down'
    pydirectinput.keyDown(direct_key, _pause=False)
    winmm.timeBeginPeriod(1)
    #time.sleep(delta_time-0.04-(time.perf_counter()-begtime))
    time.sleep(delta_time-(time.perf_counter()-begtime))
    winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a')
    pydirectinput.keyUp(shoot_key)
    if shoot_key == 'c':
        time.sleep(0.1)
    pydirectinput.keyUp(direct_key, _pause=False)
    goal_keeper_pos = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
    print('direct', direct)
    print(shoot_key+'d shoot', direct_key, 'time', delta_time, 'ball pos', (pos_x, pos_y), 'keeper pos', goal_keeper_pos_a, goal_keeper_pos_b, goal_keeper_pos)
    # 射门方式 射门方向 射门力度 球员位置 球员方向 守门员位置 
    return '\t'.join([shoot_key, direct_key, str(delta_time), str(pos_x)+','+str(pos_y), str(direct), str(goal_keeper_pos)])

def smart_shoot_v0(screen_cap, is_to_left=True, is_right_foot=True, direct=None):
    """
    1) 近角度，暴射门 2~2.5 ，近门柱
    2) DD射门，更新检测当前位置信息，如果不适合射门，则转变为假射停球，油炸丸子往空挡位置走，再次更新射门角度，选择打门
    3) 禁区外ZD射门，更新检测当前位置信息，如果不适合射门，射门可以通过shift拉球来增加射门角度,再继续ZD
    """
    #pydirectinput.keyDown('w')
    #pydirectinput.keyDown('s')
    pydirectinput.keyDown('a')
    #time.sleep(0.04)
    #pydirectinput.keyUp('w')
    begtime = time.perf_counter()
    #计算射门时间
    goal_keeper_pos_a = None
    goal_keeper_pos_b = None
    try:
        minimap_img = screen_cap.getminimap()
        pos_x, pos_y = screen_cap.detect_ball_pos(minimap_img, is_to_left)
        goal_keeper_pos_a = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
        #获取当前player的方向,是否是近角度
        
        pos_y_r = pos_y - 100
        if pos_x > 180:
            pos_x = 360-pos_x
        zd_direct, zd_time, cd_direct, cd_time = shoot_direct_get(direct, pos_x, pos_y_r, is_to_left, is_right_foot)
        #d_pos_y = abs(pos_y)
        #根据守门员占位来判断射门方式
        if goal_keeper_pos_a[1] > 100:
            # up direct
            shoot_direct = 0
        else:
            # down direct
            shoot_direct = 4
        if shoot_direct == zd_direct:
            delta_time  = zd_time
            shoot_key = 's'
        else:
            delta_time = cd_time
            shoot_key = 'c'
    except Exception as e:
        print('fail', e)
        time.sleep(0.07)
        pydirectinput.keyDown('x')
        time.sleep(0.08)
        pydirectinput.keyUp('x')
        time.sleep(0.07)
        pydirectinput.keyUp('a')
        return
    if shoot_key == 'c':
        time.sleep(0.05)
    else:
        time.sleep(0.001)
    try:
        goal_keeper_pos_b = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
    except:
        goal_keeper_pos_b = goal_keeper_pos_a
        #print('same')
    pydirectinput.keyDown(shoot_key)
    if shoot_direct == 0:
        direct_key = 'up'
    else:
        direct_key = 'down'
    pydirectinput.keyDown(direct_key, _pause=False)
    winmm.timeBeginPeriod(1)
    #time.sleep(delta_time-0.04-(time.perf_counter()-begtime))
    time.sleep(delta_time-(time.perf_counter()-begtime))
    winmm.timeEndPeriod(1)
    pydirectinput.keyUp('a')
    pydirectinput.keyUp(shoot_key)
    if shoot_key == 'c':
        time.sleep(0.1)
    pydirectinput.keyUp(direct_key, _pause=False)
    goal_keeper_pos = screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
    print('direct', direct)
    print(shoot_key+'d shoot', direct_key, 'time', delta_time, 'ball pos', (pos_x, pos_y), 'keeper pos', goal_keeper_pos_a, goal_keeper_pos_b, goal_keeper_pos)
    # 射门方式 射门方向 射门力度 球员位置 球员方向 守门员位置 
    return '\t'.join([shoot_key, direct_key, str(delta_time), str(pos_x)+','+str(pos_y), str(direct), str(goal_keeper_pos)])