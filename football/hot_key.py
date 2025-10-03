#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File :
# Author:
# Date : 2022/10/19

from ast import For
import sys
import os
import pydirectinput
import win32con
import win32gui
import win32api
import win32process
import ctypes
import ctypes.wintypes
from ctypes import *
from ctypes.wintypes import MSG
from threading import Thread, activeCount, enumerate
import time
from PIL import ImageGrab
import inspect
import cv2
import random
import pickle
import numpy as np

from football.keys import vitual_keymap, system_keys
from football.screen_capture import ScreenCap, sub_frame
from football.skill_move import *
#from football.smart_pass import *
#from football.smart_change_player import *
from shoot import strategy_shoot
from football.smart_shoot import smart_shoot
from football.auto_skillmove import AutoSkillMove
import collections
from enum import Enum

winmm = ctypes.WinDLL('winmm')

WH_KEYBOARD_LL = 13  # （2）变量声明
WM_KEYDOWN = 0x100
WM_KEYUP = 0x101


def _async_raise(tid, exctype):
    """raises the exception, performs cleanup if needed"""
    if not inspect.isclass(exctype):
        raise TypeError("Only types can be raised (not instances)")
    res = ctypes.pythonapi.PyThreadState_SetAsyncExc(
        tid, ctypes.py_object(exctype))
    if res == 0:
        raise ValueError("invalid thread id")
    elif res != 1:
        # """if it returns a number greater than one, you're in trouble,
        # and you should call it again with exc=NULL to revert the effect"""
        ctypes.pythonapi.PyThreadState_SetAsyncExc(tid, 0)
        raise SystemError("PyThreadState_SetAsyncExc failed")

class SaveMode(Enum):
    NONE = 0
    PASS = 1    # 传球
    SHOOT = 2   # 射门
    SKILL = 3   # 花式

class Hotkey(object):
    user32 = ctypes.windll.user32
    hkey_list = {}
    hkey_flags = {}  # 按下
    hkey_running = {}  # 启停
    _reg_list = {}  # 待注册热键信息
    direct = [0, 0, 0, 0] # up right down left
    state_press_dict = {} # Q E C S
    to_left = True  # 是否往左边进攻
    is_attack = True  # 是否处在进攻状态
    ball_pos_history = []
    ball_speed = (0, 0)
    screen_cap = ScreenCap()
    auto_skill_move = AutoSkillMove(screen_cap, direct)
    log_file = open('log.txt', 'a')
    LOG_SHOOT_RECORD = ''
    LOG_PLAYER_RECORD = ''
    hooked = None
    tid = None
    is_direct_open = True
    save_poslogs = []
    save_passlog = None
    save_pass_log = None
    save_img_data = [None, None]
    skill_log_file = open('skill_move.pkl', 'ba')
    pass_log_file = open('pass.pkl', 'ba')
    smart_pass_log_file = open('smart_pass.pkl', 'ba')
    change_player_log_file = open('change_player.pkl', 'ba')
    smart_shoot_log_file = open('smart_shoot.txt', 'a+')
    save_mode = SaveMode.NONE

    def _keyboard_listener(self, nCode, wParam, lParam):
        # if wParam == WM_KEYDOWN:
        #    return self.user32.CallNextHookEx(self.hooked, nCode, wParam, lParam)
        hookedKey = chr(0xFFFFFFFF & lParam[0])
        keycode = 0xFFFFFFFF & lParam[0]
        #print(keycode, 'wParam', wParam, time.perf_counter())
        # if keycode == 65:
        #    print(keycode, 'wParam', wParam, time.perf_counter())
        if self.is_direct_open and keycode >= 37 and keycode <= 40:
            self.direct[(keycode-34) % 4] = time.perf_counter()
            #print(hookedKey, keycode, 'wParam',wParam)
        elif keycode in {vitual_keymap['Q'], vitual_keymap['E'], vitual_keymap['C'], vitual_keymap['S'], win32con.VK_SPACE}:
            self.state_press_dict[keycode] = time.perf_counter()
            #print(hookedKey, keycode, 'wParam',wParam)
        """
        if keycode == vitual_keymap['Q']:
            if wParam == WM_KEYUP:
                #if 0 != self.user32.GetAsyncKeyState(win32con.VK_SPACE):
                #print('4563456345')
                time.sleep(0.4)
                pydirectinput.keyDown(vitual_keymap['2'])
                time.sleep(0.1)
                pydirectinput.keyUp(vitual_keymap['2'])
        """
        return self.user32.CallNextHookEx(self.hooked, nCode, wParam, lParam)

    def regist_keyboard_hooker(self, func):

        CMPFUNC = CFUNCTYPE(c_int, c_int, c_int, POINTER(c_void_p))
        pointer_func = CMPFUNC(func)
        self.hooked = self.user32.SetWindowsHookExA(
            WH_KEYBOARD_LL,
            pointer_func,
            None,
            0
        )
        if not self.hooked:
            print('regist fail')
            return False
        print('regist succ')
        msg = MSG()
        self.user32.GetMessageA(byref(msg), 0, 0, 0)
        return True

    def unregist_keyboard_hooker(self):
        if self.hooked is None:
            return
        self.user32.UnhookWindowsHookEx(self.hooked)
        self.hooked = None

    def regiskey(self, hwnd=None, flagid=0, fnkey=win32con.MOD_ALT, vkey=win32con.VK_F9):
        return self.user32.RegisterHotKey(hwnd, flagid, fnkey, vkey)

    def get_reginfo(self):
        return self._reg_list

    def get_id(self, func):
        self_id = None
        for id in self.get_reginfo():
            if self.get_reginfo()[id]["func"] == func:
                self_id = id
                break
        if self_id:
            self.hkey_running[self_id] = True
        return self_id

    def reg(self, key, func, args=None):
        id = int(str(round(time.time()*10))[-6:])
        fnkey = key[0]
        vkey = key[1]
        info = {
            "fnkey": fnkey,
            "vkey": vkey,
            "func": func,
            "args": args,
            "func_name": func.__name__
        }
        self._reg_list[id] = info
        print('regist info', id, info)  # 这里待注册的信息
        time.sleep(0.2)
        return id

    def fast_reg(self, id, key=(0, win32con.VK_HOME), func=lambda: print('热键注册开始')):
        if not self.regiskey(None, id, key[0], key[1]):
            print("热键注册失败")
            return None
        self.hkey_list[id] = func
        self.hkey_flags[id] = False
        return id
    
    def release_all_pressed_keys(self):
        is_push = self.user32.GetAsyncKeyState(vitual_keymap['Q'])
        if is_push != 0:
            pydirectinput.keyUp('q')
        is_push = self.user32.GetAsyncKeyState(vitual_keymap['E'])
        if is_push != 0:
            pydirectinput.keyUp('e')
        is_push = self.user32.GetAsyncKeyState(vitual_keymap['C'])
        if is_push != 0:
            pydirectinput.keyUp('c')
        is_push = self.user32.GetAsyncKeyState(vitual_keymap['S'])
        if is_push != 0:
            pydirectinput.keyUp('s')
        #pydirectinput.keyUp('left', _pause=False)
        #pydirectinput.keyUp('right', _pause=False)
        #pydirectinput.keyUp('up', _pause=False)
        #pydirectinput.keyUp('down', _pause=False)
        pydirectinput.keyUp('shift', _pause=False)
        print('release all keys')

    def run(self):
        for id in self._reg_list:
            reg_info = self._reg_list[id]
            fnkey = reg_info["fnkey"]
            vkey = reg_info["vkey"]
            func = reg_info["func"]
            self.fast_reg(id, (fnkey, vkey), func)

        try:
            msg = ctypes.wintypes.MSG()
            while True:
                # for i in range(10):
                #print('count', i)
                if self.user32.GetMessageA(ctypes.byref(msg), None, 0, 0) != 0:
                    #print('wParam', msg.wParam, 'message', msg.message,'time', msg.time, self.user32.GetMessageTime())
                    if msg.message == win32con.WM_HOTKEY:
                        #print('wParam', msg.wParam)
                        # if msg.wParam == win32con.VK_END:
                        #  print('exit')
                        #  break
                        if msg.wParam in self._reg_list:
                            #self.hkey_flags[msg.wParam] = True
                            regist_info = self._reg_list[msg.wParam]
                            #print('get info', msg.wParam, regist_info)
                            fn = regist_info['func']
                            #print(fn.__name__)
                            t = time.perf_counter() - 6
                            #print(t, msg.time/1000)
                            if t - msg.time/1000 > 10.2:
                                continue
                            fn()
                            #try:
                            #    fn()
                            #except:
                            #    pass
                            if fn.__name__.startswith('_call_strategy_skillmove'):
                                self.release_all_pressed_keys()
                                self.is_direct_open = True
                            #print('wParam', msg.wParam, 'message', msg.message,'time', msg.time/1000, self.user32.GetMessageTime(), t, t-msg.time/1000)
                    self.user32.TranslateMessage(ctypes.byref(msg))
                    self.user32.DispatchMessageA(ctypes.byref(msg))
                else:
                    print('lll')
        finally:
            for id in self.hkey_list:
                self.user32.UnregisterHotKey(None, id)

    def _call_strategy_shoot(self):
        try:
            minimap_img = self.screen_cap.getminimap()
            pos = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
            # pydirectinput.keyDown('w')
            # time.sleep(0.02)
            start = time.perf_counter()
            pydirectinput.keyDown('a')
            if pos is not None:
                player_img = self.screen_cap.get_player_img(pos[0] < 180)
            delta_time = time.perf_counter() - start
            is_to_left = None
            if pos is None:
                pos_x = None
                pos_y = None
            else:
                pos_x, pos_y = pos
                is_to_left = True
                if pos_x >= 180:
                    pos_x = 360 - pos_x
                    is_to_left = False
            # get goal keeper pos
            shoot_angel = None
            goal_keeper_pos = None
            if is_to_left is not None:
                goal_keeper_pos = self.screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=is_to_left, is_self=False)
                shoot_angel = self.screen_cap.compute_shoot_angel(
                    goal_keeper_pos, (pos_x, pos_y))
            ret = strategy_shoot(pos_x, pos_y, start, shoot_angel)
            if isinstance(ret, str):
                self.LOG_SHOOT_RECORD = ret
                #self.LOG_PLAYER_RECORD = self.screen_cap.recognize_playername(player_img)
        except Exception as e:
            print(e)
            print(e.args)

    def _call_skill_move(self):
        pass

    def _call_strategy_skillmove_tritouch_turn(self):
        self.is_direct_open = False
        print('direct', self.direct)
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            print('return')
            return
        target_direct = tritouch_turn_around(cur_direct, True)
        self.direct = set_direct(target_direct)
        print('tritouch_turn', cur_direct)
        self.is_direct_open = True
    
    def _call_strategy_skillmove_marseille_slalom(self):
        self.is_direct_open = False
        print('direct', self.direct)
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            print('return')
            return
        marseille_slalom(cur_direct, True)
        print('marseille_slalom _call_strategy_skillmove_marseille_slalom', cur_direct)

    def _call_strategy_skillmove_stop_forward(self):
        self.is_direct_open = False
        print('direct', self.direct)
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            print('return')
            return
        stop_and_forward(cur_direct)
        print('stop_and_forward', cur_direct)

    def _call_Q_forward(self):
        self.is_direct_open = False
        #print('direct', self.direct)
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            print('return')
            return
        #pydirectinput.keyDown('e')
        #time.sleep(0.1)
        #pydirectinput.keyUp('e')
        #pydirectinput.keyDown('e')
        #time.sleep(0.06)
        #pydirectinput.keyUp('e')
        #time.sleep(0.16)
        #target_direct = bull_tail(cur_direct, False)
        if 0 != self.user32.GetAsyncKeyState(win32con.VK_SPACE):
            target_direct = forward_keqiu(cur_direct, True)
        else:
            target_direct = Q_forward_keqiu(cur_direct, True)
        #self.direct = set_direct(target_direct)
        self.is_direct_open = True
        print('return', cur_direct)

    def _call_smart_skill_bull_tail(self):
        self.is_direct_open = False
        print('direct', self.direct)
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            print('return')
            return
        #pydirectinput.keyDown('e')
        #time.sleep(0.1)
        #pydirectinput.keyUp('e')
        #pydirectinput.keyDown('e')
        #time.sleep(0.06)
        #pydirectinput.keyUp('e')
        #time.sleep(0.16)
        target_direct = bull_tail(cur_direct, False)
        #target_direct = short_bull_tail(cur_direct, True)
        self.direct = set_direct(target_direct)
        self.is_direct_open = True
        print('bull_tail return', cur_direct)

    def _call_smart_auto_skillmove(self):
        """
        执行基于当前游戏状态的智能自动技能花式移动：

        此方法执行以下步骤：
        1. 捕获小地图图像
        2. 在小地图上检测球的位置
        3. 确定球周围的安全空间
        4. 分析可能的移动方向
        5. 选择最佳方向进行技能花式移动
        6. 执行所选的技能花式移动

        该方法还测量并记录了过程中每个主要步骤所花费的时间。

        注意：此方法依赖于几个辅助函数，并假设某些游戏状态信息可用（例如，self.to_left，self.screen_cap）。
        """
        #print('before direct', self.direct, get_direct(self.direct))
        self.is_direct_open = False
        START_TIME = time.perf_counter()
        results = self.auto_skill_move.skill_move(self.to_left, self.direct)
        if results is not None:
            t, cur_direct, target_direct, direct_scores, regions, ball_pos, ball_pos_img, minimap_img = results
        else:
            print('null')
            self.is_direct_open = True
            return 
        END_TIME = time.perf_counter()
        MAP_TIME = END_TIME - START_TIME
        self.direct = set_direct(target_direct)
        self.is_direct_open = True
        print('时间消耗 总计:%dms from%dto%d %s'%(int(1000*MAP_TIME), cur_direct, target_direct, t))
        self.save_poslogs = []
        self.save_poslogs.append(PosLog(minimap_img, ball_pos, ball_pos_img, START_TIME, t, target_direct, cur_direct))
        CUR_TIME = time.perf_counter()
        minimap_img = self.screen_cap.getminimap()
        #print('get minimap_img')
        ball_pos = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
        ball_pos_img = sub_frame(
                minimap_img, (ball_pos[0]-20, ball_pos[1]-20, 40, 40))
        self.save_poslogs.append(PosLog(minimap_img, ball_pos, ball_pos_img, CUR_TIME, 'empty', target_direct, target_direct))
        ##PosLog = collections.namedtuple('PosLog', ['img', 'ball_pos', 'ball_img', 'time', 'skill', 'direct', 'cur_direct'])
        ##PosLog(minimap_img, ball_pos, s_img, timestamp, 'qe', next_direct, next_direct)
        
        #print('after direct', self.direct, get_direct(self.direct))
    
    def _call_smart_bulltail(self):
        """

        """
        
        self.is_direct_open = False
        #print('direct beg', self.direct)
        START_TIME = time.perf_counter()
        cur_direct = get_direct(self.direct)
        #bull_tail(cur_direct, is_right)
        
        if cur_direct is None:
            return
        try:
            BEG_TIME = time.perf_counter()
            minimap_img = self.screen_cap.getminimap()
            minimap_timestamp = BEG_TIME
            # try:
            #    cv2.imwrite('data/mini_map2.png', minimap_img)
            # except:
            #    pass
            END_TIME = time.perf_counter()
            MAP_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            ball_pos = self.screen_cap.detect_ball_pos(
                minimap_img, self.to_left)
            # time.sleep(0.9)
            #ball_pos_new = self.screen_cap.update_ball_pos(self.screen_cap.getminimap(), ball_pos)
            #print('ballpos',ball_pos, 'new ', ball_pos_new)
            END_TIME = time.perf_counter()
            DETECT_BALL_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            direct_set = self.screen_cap.space_by_ball_pos(ball_pos, delta=40)
            END_TIME = time.perf_counter()
            SPACE_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            ball_pos_img = sub_frame(
                minimap_img, (ball_pos[0]-20, ball_pos[1]-20, 40, 40))
            ball_pos_img_ = cv2.cvtColor(ball_pos_img, cv2.COLOR_BGR2HLS)
            result_space = detect_direct_safe_space(ball_pos_img_, direct_set)
            sorted_directs = sort_direct(
                cur_direct, result_space, ball_pos, is_to_left=self.to_left)
            END_TIME = time.perf_counter()
            MOVE_TIME = END_TIME - BEG_TIME
            #random_num = int(random.random()*1000)
            #cv2.imwrite("c_%d.png"%(random_num), ball_pos_img)
        except Exception as e:
            sorted_directs = []
            print('ERROR', e)
        if len(sorted_directs) == 0:
            self.save_poslogs = []
            return
        # print(move_directs)
        #key info : cur_direct, ball_pos, result_space, sorted_directs
        END_TIME = time.perf_counter()
        #检查result_space当中左右方向是否适合突破
        target_direct = smart_bulltail(cur_direct, sorted_directs, result_space)
        self.is_direct_open = True
        #print('time cost', END_TIME-START_TIME, 'map', MAP_TIME,'detect', DETECT_BALL_TIME,'space', SPACE_TIME, 'move direct', MOVE_TIME)
        print('time cost total:%dms map:%dms detect:%dms space:%dms move:%dms' % (int((END_TIME-START_TIME)
              * 1000), int(1000*MAP_TIME), int(1000*DETECT_BALL_TIME), int(1000*SPACE_TIME), int(1000*MOVE_TIME)), cur_direct,'to targart', target_direct)


    def _call_strategy_skillmove(self):
        self.is_direct_open = False
        #print('direct beg', self.direct)
        START_TIME = time.perf_counter()
        cur_direct = get_direct(self.direct)
        if cur_direct is None:
            return
        #fake_shoot(cur_direct, cur_direct+3)
        #ex_short_bull_tail(cur_direct, True)
        #bull_tail(cur_direct, True)
        #tornado_turn_around(cur_direct, True)
        #tritouch_turn_around(cur_dirAect, True)
        #meixi_tail(cur_direct, True)
        # time.sleep(0.58)
        #Croquetas(cur_direct+1, True)
        #ballroll(cur_direct, True)
        #return
        #danqi_zongbai(cur_direct, True)
        
        #boll_roll_laqiu(cur_direct, True) # and next marseille_slalom
        #marseille_slalom((cur_direct+1)%8, True)
        try:
            BEG_TIME = time.perf_counter()
            minimap_img = self.screen_cap.getminimap()
            minimap_timestamp = BEG_TIME
            # try:
            #    cv2.imwrite('data/mini_map2.png', minimap_img)
            # except:
            #    pass
            END_TIME = time.perf_counter()
            MAP_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            ball_pos = self.screen_cap.detect_ball_pos(
                minimap_img, self.to_left)
            # time.sleep(0.9)
            #ball_pos_new = self.screen_cap.update_ball_pos(self.screen_cap.getminimap(), ball_pos)
            #print('ballpos',ball_pos, 'new ', ball_pos_new)
            END_TIME = time.perf_counter()
            DETECT_BALL_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            direct_set = self.screen_cap.space_by_ball_pos(ball_pos, delta=40)
            END_TIME = time.perf_counter()
            SPACE_TIME = END_TIME - BEG_TIME
            BEG_TIME = END_TIME
            ball_pos_img = sub_frame(
                minimap_img, (ball_pos[0]-20, ball_pos[1]-20, 40, 40))
            ball_pos_img_ = cv2.cvtColor(ball_pos_img, cv2.COLOR_BGR2HLS)
            result_space = detect_direct_safe_space(ball_pos_img_, direct_set)
            sorted_directs = sort_direct(
                cur_direct, result_space, ball_pos, is_to_left=self.to_left)
            END_TIME = time.perf_counter()
            MOVE_TIME = END_TIME - BEG_TIME
            #random_num = int(random.random()*1000)
            #cv2.imwrite("c_%d.png"%(random_num), ball_pos_img)
        except Exception as e:
            sorted_directs = []
            print('ERROR', e)
        if len(sorted_directs) == 0:
            self.save_poslogs = []
            return
        # print(move_directs)
        END_TIME = time.perf_counter()
        self.save_poslogs = smart_skill_move(
            cur_direct, sorted_directs, result_space, self.screen_cap, self.to_left, [minimap_img, ball_pos, ball_pos_img, minimap_timestamp])
        #print('time cost', END_TIME-START_TIME, 'map', MAP_TIME,'detect', DETECT_BALL_TIME,'space', SPACE_TIME, 'move direct', MOVE_TIME)
        print('time cost total:%dms map:%dms detect:%dms space:%dms move:%dms' % (int((END_TIME-START_TIME)
              * 1000), int(1000*MAP_TIME), int(1000*DETECT_BALL_TIME), int(1000*SPACE_TIME), int(1000*MOVE_TIME)))
        #print('save_poslogs',self.save_poslogs)
        #random_num = int(random.random()*1000)
        #d = 'l' if self.to_left else 'r'
        #if ball_pos_img is not None:
        #    try:
        #        name = "data/c_%s_%d_%d_%s_%d" % (skill,
        #                                          cur_direct, target_direct, d, random_num)
        #        self.save_img_data = [
        #            name, ball_pos_img, second_img, next_direct]
        #        print(name)
                #print('s  d  alls')
                # for r in move_directs:
                #    print(r)
        #    except:
        #        self.save_img_data = [None, None]

        #print('direct', cur_direct, direct_func[cur_direct].__name__, direct_func[next_direct].__name__)
        #print('direct end', self.direct)
        """
        pydirectinput.keyDown('shift')
        pydirectinput.keyDown('up')
        time.sleep(0.2) 
        pydirectinput.keyUp('up')
        pydirectinput.keyUp('shift')
        pydirectinput.keyDown('q')  
        pydirectinput.keyDown('e')
        pydirectinput.keyUp('q')
        pydirectinput.keyDown('right')
        time.sleep(0.8)
        pydirectinput.keyUp('right')
        pydirectinput.keyUp('e')
        """

    def _call_exit(self):
        print('exit')
        self.close()
        _async_raise(self.tid, SystemExit)
        pid = os.getpid()
        kill_cmd = 'taskkill -f -pid %s' % (pid)
        #os.popen(kill_cmd)
        sys.exit(0)

    def _call_smart_fake_shoot(self):
        # 先判断是否在移动
        cur_direct = get_direct(self.direct)
        
        if self.to_left and cur_direct in {1,2,3}:
            self._call_strategy_skillmove_tritouch_turn()
        elif not self.to_left and cur_direct in {7,5,6}:
            self._call_strategy_skillmove_tritouch_turn()
        else:
            self._call_fake_shoot()
        print('cur_direct',cur_direct)
    
    def _reset_direct_after_fake_shoot(self, pos_x, pos_y):
        if pos_x > 180:
            pos_x = 360 - pos_x
        ratio = (pos_y-100) / pos_x
        is_pos = True
        if ratio < 0:
            is_pos = False
            ratio = -ratio
        #direct = left up right down
        if not self.to_left:
            if ratio < 0.4:
                self.direct = [0, 500, 0, 0] # to right
            elif ratio >= 0.4 and ratio < 1.5:
                if is_pos:
                    self.direct = [500, 500, 0, 0] # right up
                else:
                    self.direct = [0, 500, 500, 0] # right down
            elif ratio >= 1.5:
                if is_pos:
                    self.direct = [500, 0, 0, 0] # up
                else:
                    self.direct = [0, 0, 500, 0] # down
        else:
            if ratio < 0.4:
                self.direct = [0, 0, 0, 500] # to left
            elif ratio >= 0.4 and ratio < 1.5:
                if is_pos:
                    self.direct = [500, 0, 0, 500] # left up
                else:
                    self.direct = [0, 0, 500, 500] # left down
            elif ratio >= 1.5:
                if is_pos:
                    self.direct = [500, 0, 0, 0] # up
                else:
                    self.direct = [0, 0, 500, 0] # down
        print('reset ', self.direct, get_direct(self.direct), (pos_x, pos_y), ratio)
        
    def _call_fake_shoot(self):
        #pydirectinput.keyDown('q')
        #pydirectinput.keyDown('c')
        time.sleep(0.012)
        pydirectinput.keyDown('d', _pause=False)
        #time.sleep(0.12)
        time.sleep(0.23)
        try:
            minimap_img = self.screen_cap.getminimap()
            pos_x, pos_y = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
        except:
            pos_x, pos_y = -1, 0
        pydirectinput.keyDown(pass_key, _pause=False)
        time.sleep(0.05)
        is_stop=True
        #if 0 != self.user32.GetAsyncKeyState(win32con.VK_UP) or 0 != self.user32.GetAsyncKeyState(win32con.VK_DOWN) or 0 != self.user32.GetAsyncKeyState(win32con.VK_LEFT) or 0 != self.user32.GetAsyncKeyState(win32con.VK_RIGHT):
        #        is_stop = False
        pydirectinput.keyUp(pass_key, _pause=False)
        pydirectinput.keyUp('d', _pause=False)
        time.sleep(0.05)
        #pydirectinput.keyUp('c')
        #pydirectinput.keyUp('q')
        """
        
        if is_stop and pos_x >= 0:
            self._reset_direct_after_fake_shoot(pos_x, pos_y)
            time.sleep(0.1)
            #self._call_strategy_skillmove_niuweiba()
            self._call_strategy_skillmove()
            print('fake shoot, and marseille move')
        else:
            print('fake shoot')
        """
        self.is_direct_open = True

    def _call_smart_green(self):
        """
        智能地通过绿射来过人
        - 当启动绿射地时候，
            - 对面有人过来封堵，那么可以EC强制取消，花式过人xcvbnm./*，再寻找机会打门
            - 没有人封堵，则直接根据守门员的位置打门
        """
        return

    def _call_ZD(self):
        pydirectinput.keyDown('w')
        pydirectinput.keyDown('s')
        pydirectinput.keyDown('a')
        time.sleep(0.04)
        pydirectinput.keyUp('w')
        winmm.timeBeginPeriod(1)
        time.sleep(0.22)
        winmm.timeEndPeriod(1)
        pydirectinput.keyUp('a')
        pydirectinput.keyUp('s')

    def _call_wdd_shoot(self):
        times = []
        direct = get_direct(self.direct)
        # pydirectinput.keyDown('w')
        # time.sleep(0.02)
        times.append(time.perf_counter())
        pydirectinput.keyDown('a', _pause=False)
        goal_keeper_pos = None
        pos_x, pos_y = None, None
        try:
            minimap_img = self.screen_cap.getminimap()
            pos_x, pos_y = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
            goal_keeper_pos = self.screen_cap.detect_goalkeeper_pos(
                        minimap_img, is_to_left=self.to_left, is_self=False)
            if pos_x < 50 or pos_x > 310:
                shoot_time = 0.15
            else:
                shoot_time = 0.165
            if goal_keeper_pos[1] > 100:
                direct_key = 'up'
            else:
                direct_key = 'down'
        except:
            direct_key = 'up'
            if 0 != self.user32.GetAsyncKeyState(win32con.VK_UP):
                direct_key = 'up'
            elif 0 != self.user32.GetAsyncKeyState(win32con.VK_DOWN):
                direct_key = 'down'
            shoot_time = 0.175
        
        winmm.timeBeginPeriod(1)
        #direct_key = 'up'
        #if 0 != self.user32.GetAsyncKeyState(win32con.VK_UP):
        #    direct_key = 'up'
        #elif 0 != self.user32.GetAsyncKeyState(win32con.VK_DOWN):
        #    direct_key = 'down'
        time.sleep(0.03)
        # time.sleep(0.266)
        if direct_key is not None:
            pydirectinput.keyDown(direct_key, _pause=False)
        time.sleep(shoot_time)
        winmm.timeEndPeriod(1)
        times.append(time.perf_counter())
        # pydirectinput.keyUp('w')
        pydirectinput.keyUp('a', _pause=False)
        winmm.timeBeginPeriod(1)
        # 50ms ~ 80ms
        time.sleep(0.06)
        winmm.timeEndPeriod(1)
        times.append(time.perf_counter())
        pydirectinput.keyDown('a', _pause=False)
        # pydirectinput.keyDown('a')
        winmm.timeBeginPeriod(1)
        time.sleep(0.05)
        winmm.timeEndPeriod(1)
        # pydirectinput.keyUp('a')
        pydirectinput.keyUp('a', _pause=False)
        time.sleep(0.06)
        if direct_key is not None:
            pydirectinput.keyUp(direct_key, _pause=False)
        """
        pydirectinput.keyDown('a', _pause=False)
        # pydirectinput.keyDown('a')
        winmm.timeBeginPeriod(1)
        time.sleep(0.05)
        winmm.timeEndPeriod(1)
        # pydirectinput.keyUp('a')
        pydirectinput.keyUp('a', _pause=False)
        """
        print('Wdd shoot: a:', str(
            (times[1]-times[0])*1000), ' b:', str((times[2]-times[1])*1000), shoot_time, goal_keeper_pos, direct_key, 'pos', (pos_x, pos_y))
        #
        self.LOG_SHOOT_RECORD = '\t'.join(['dd', direct_key, str(shoot_time), str(pos_x)+','+str(pos_y), str(direct), str(goal_keeper_pos)])
    def _call_goal_keeper_move(self, direct_key='up'):
        #direct_key = None
        if 0 != self.user32.GetAsyncKeyState(win32con.VK_UP):
            direct_key = 'up'
        elif 0 != self.user32.GetAsyncKeyState(win32con.VK_DOWN):
            direct_key = 'down'
        pydirectinput.keyDown('`', _pause=False)
        pydirectinput.keyDown(direct_key, _pause=False)
        time.sleep(0.4*2)
        pydirectinput.keyUp(direct_key, _pause=False)
        pydirectinput.keyUp('`', _pause=False)
        print('call goal keeper move ', str(direct_key))

    def _call_qw(self):
        #is_push_q = self.user32.GetAsyncKeyState(vitual_keymap['Q'])
        # if is_push_q == 0:
        #    return
        minimap_img = self.screen_cap.getminimap()
        pos = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
        if pos is None:
            print('pos is None')
            return
        pos_x, pos_y = pos
        is_to_left = self.to_left
        if pos_x >= 180:
            pos_x = 360 - pos_x
            is_to_left = False
        dis_y = abs(pos_y-100)
        if dis_y >= 30:
            pydirectinput.keyDown('s')
            pydirectinput.keyDown('q')
            pydirectinput.keyDown('w')
            time.sleep(0.4)
            pydirectinput.keyUp('q')
            pydirectinput.keyUp('w')
            pydirectinput.keyUp('s')
        print('call QW, is_push_q', pos)

    def _call_QW_pass(self):
        #1）定位球员位置，
        #2）根据球员位置和当前方向键来确定传球力度的大小
        pass
    #def _call_press(self):
        """
        
        minimap_img = self.screen_cap.getminimap()
        ball_pos = self.screen_cap.detect_ball_pos(minimap_img, not self.to_left)
        if ball_pos is not None:
            #移动门将
            if ball_pos[1] > 100:
                pydirectinput.keyDown('`')
                pydirectinput.keyDown('up', _pause=False)
                time.sleep(0.5)
                pydirectinput.keyUp('up', _pause=False)
                pydirectinput.keyUp('`')
            else:
                pydirectinput.keyDown('`')
                pydirectinput.keyDown('down', _pause=False)
                time.sleep(0.5)
                pydirectinput.keyUp('down', _pause=False)
                pydirectinput.keyUp('`')
        """
        """
        
        is_in_press = self.screen_cap.get_press_status(
            is_left=not self.to_left)
        if not is_in_press:
            print('not in press')
            pydirectinput.keyDown('f4')
            time.sleep(0.1)
            pydirectinput.keyUp('f4')
            time.sleep(0.3)
        else:
            print('already in press')
            pydirectinput.keyDown('f4')
            time.sleep(0.1)
            pydirectinput.keyUp('f4')
            time.sleep(0.2)
            pydirectinput.keyDown('f4')
            time.sleep(0.1)
            pydirectinput.keyUp('f4')
            time.sleep(0.3)
        #minimap_img = self.screen_cap.getminimap()
        #ball_pos = self.screen_cap.detect_ball_pos(
        #        minimap_img, self.to_left)
        print('press')
        """

    def _record_ok(self):
        if self.LOG_SHOOT_RECORD != '':
            self.log_file.write(self.LOG_SHOOT_RECORD + '\t0\n')
            self.LOG_SHOOT_RECORD = ''
        if self.save_poslogs != []:
            pickle.dump([self.save_poslogs, 0], self.skill_log_file)
            self.save_poslogs = []
            print('record 0 skill')

    def _record_less(self):
        #self.log_file.write(self.LOG_SHOOT_RECORD + ' ' + self.LOG_PLAYER_RECORD +' -1\n')
        if self.LOG_SHOOT_RECORD != '':
            self.log_file.write(self.LOG_SHOOT_RECORD + '\t-1\n')
            self.LOG_SHOOT_RECORD = ''
        if self.save_poslogs != []:
            pickle.dump([self.save_poslogs, -1], self.skill_log_file)
            self.save_poslogs = []
            print('record -1 skill')


    def _record_more(self):
        if self.LOG_SHOOT_RECORD != '':
            self.log_file.write(self.LOG_SHOOT_RECORD + '\t-2\n')
            self.LOG_SHOOT_RECORD = ''
        if self.save_poslogs != []:
            pickle.dump([self.save_poslogs, -2], self.skill_log_file)
            self.save_poslogs = []
            print('record -2 skill')
    
    def _record_out(self):
        if self.LOG_SHOOT_RECORD != '':
            self.log_file.write(self.LOG_SHOOT_RECORD + '\t2\n')
            self.LOG_SHOOT_RECORD = ''
    def _record_in(self):
        """
        方向偏的比较少
        """
        if self.LOG_SHOOT_RECORD != '':
            self.log_file.write(self.LOG_SHOOT_RECORD + '\t-2\n')
            self.LOG_SHOOT_RECORD = ''

    def _call_to_left(self):
        self.to_left = True
        #minimap_img = self.screen_cap.getminimap()
        #self.screen_cap.detect_goalkeeper_pos(minimap_img, is_to_left=self.to_left, is_self=False)
        print('set to left')

    def _call_to_right(self):
        self.to_left = False
        #minimap_img = self.screen_cap.getminimap()
        #self.screen_cap.detect_goalkeeper_pos(minimap_img, is_to_left=self.to_left, is_self=False)
        print('set to right')

    def get_direct_press(self):
        # up down left right
        direct_map = {'1000':0, '1001':1, '0001':2, '0101':3, '0100':4, '0110':5, '0010':6, '1010':7}
        k = ''
        if 0 != self.user32.GetAsyncKeyState(system_keys['up']):
            k += '1'
        else:
            k += '0'
        if 0 != self.user32.GetAsyncKeyState(system_keys['down']):
            k += '1'
        else:
            k += '0'
        if 0 != self.user32.GetAsyncKeyState(system_keys['left']):
            k += '1'
        else:
            k += '0'
        if 0 != self.user32.GetAsyncKeyState(system_keys['right']):
            k += '1'
        else:
            k += '0'
        #print('k', k)
        if k in direct_map:
            #print('k', k, direct_map[k])
            return direct_map[k]
        return None

    def get_direct(self):
        return get_direct(self.direct)

    def _call_smart_pass_new(self):
        def do_pass(pass_way, pass_degree, direct):
            if pass_way == 'zs':
                keys = ['s', pass_key]
            elif pass_way == 's':
                keys = [pass_key]
            elif pass_way == 'za':
                keys = ['s', long_pass_key]
            elif pass_way == 'a':
                keys = [long_pass_key]
            for k in keys:
                pydirectinput.keyDown(k)
            time.sleep(0.05)
            direct_func[direct](t=pass_degree-0.05)
            #time.sleep(pass_degree-0.05)
            for k in keys:
                pydirectinput.keyUp(k)
        pass_direct = get_direct(self.direct)
        #print('pass direct', pass_direct)
        BEG_TIME = time.perf_counter()
        result = get_pass_by_direct(self.screen_cap, pass_direct, self.get_direct_press, self.get_direct, self.to_left)
        PASS_TIME = time.perf_counter() - BEG_TIME

        if result is None:
            print('result is none')
            return
        target_player, pass_way, pass_degree, direct, pass_direct, dump_info = result
        do_pass(pass_way, pass_degree, direct)
        print('pass', pass_way, pass_degree, direct, pass_direct, 'timer cost', PASS_TIME*1000, 'ms')
        self.save_pass_log = result
        #time.sleep(0.8)
        #new_minimap = self.screen_cap.getminimap()
        #pickle.dump([result, new_minimap], self.smart_pass_log_file)

    def _call_smart_pass(self):
        """
               0:-90°
          7:-135°  1:-45°
        6:180°        2:0°
          5:135°   3:45°
               4: 90°
        """
        def find_pass_target(player_list, face_direct, direct):
            angel_set = [-90, -45, 0, 45, 90, 135, 180, -135]
            """
            计算出来目标方向合适的传球球员
            player : (px, py, angel, dis, around_players, sim)
            direct : 
            """
            target_angel = angel_set[direct]
            for play in player_list:
                pass
            #@TODO
        player_direct = get_direct(self.direct)
        pass_key = 'd'
        minimap_img = self.screen_cap.getminimap()
        #长传
        #0.39 - 3.5格 适合距离 200-
        #0.3  - 2.6格 适合距离 
        #0.2  - 1.9格 适合距离 
        #0.1  - 1.2格 适合距离 
        pass_time = 0.2
        img_list = [(minimap_img, time.perf_counter())]
        pydirectinput.keyDown(pass_key)
        pydirectinput.keyDown('s')
        time.sleep(0.05)
        pass_direct = self.get_direct_press()
        time.sleep(pass_time-0.05)
        pydirectinput.keyUp(pass_key)
        pydirectinput.keyUp('s')
        minimap_img = self.screen_cap.getminimap()
        img_list.append((minimap_img, time.perf_counter()))
        time.sleep(0.4)
        for _ in range(2):
            time.sleep(0.45)
            minimap_img = self.screen_cap.getminimap()
            img_list.append((minimap_img, time.perf_counter()))
        
        print('pass')
        if self.save_passlog is not None:
            pickle.dump([self.save_passlog, 0], self.pass_log_file)
        self.save_passlog = PassLog(img_list, pass_direct, player_direct, 'za', pass_time)
        #try:
        #    cv2.imwrite('data/mini_map1.png', minimap_img)
        #    cv2.imwrite('data/mini_map2.png', minimap_img2)
        #    cv2.imwrite('data/mini_map3.png', minimap_img3)
        #except:
        #    pass

    def _call_change_ball_control(self):
        if self.is_attack:
            self.is_attack = False
            for _ in range(4):
                pydirectinput.keyDown('5')
                pydirectinput.keyUp('5')
                time.sleep(1)
        else:
            self.is_attack = True
            for _ in range(4):
                pydirectinput.keyDown('1')
                pydirectinput.keyUp('1')
                time.sleep(1)
    
    def _call_test_skill(self):
        player_direct = get_direct(self.direct)
        bull_tail(player_direct, False)
        #ballroll_forward(player_direct)

    def _call_auto_smart_shoot(self):
        """
        智能射门：
        1. 检测对方守门员位置
        2. 
        3. 检测起脚空间
        4. 检测射门方位空间
        """
        #print('ssssssssssssss')
        #if 0 != self.user32.GetAsyncKeyState(vitual_keymap['Q']):
        #    pydirectinput.keyDown('a')
        #    time.sleep(0.2)
        #    pydirectinput.keyUp('a')
        #    print('Q shoot')
        #if True:
        #if 0 != self.user32.GetAsyncKeyState(win32con.VK_SPACE):
        if False:
            print('_call_green_shoot_detect')
            #self.LOG_SHOOT_RECORD = self._call_green_shoot_detect(get_direct(self.direct)) 
            self.LOG_SHOOT_RECORD = self._call_green_shoot_detect_WITHOUT_keeper(get_direct(self.direct)) 
            print('_call_green_shoot_detect', self.LOG_SHOOT_RECORD)
        else:
            print('smart_shoot')
            self.LOG_SHOOT_RECORD = smart_shoot(self.screen_cap, is_to_left=self.to_left, is_right_foot=True, direct=get_direct(self.direct))
            print('smart_shoot')
        return

    def _call_green_shoot_detect_WITHOUT_keeper(self, direct):
        def get_pos_map(ball_pos, is_left):
            x, y = ball_pos
            
            #get player_pot_y
            if y < 15 or y > 185:
                return None
            if y < 50:
                player_pot_y = 163 + (50-y)*(307-163)/(50-15)
            elif y < 104:
                player_pot_y = 307 + (104-y)*(585-307)/(104-50)
            elif y < 145:
                player_pot_y = 585 + (145-y)*(752-585)/(145-104)
            else:
                player_pot_y = 752 + (186.5-y)*(900-752)/(186.5-145)
            #get player_pot_x
            if is_left:
                if x >= 55:
                    player_pot_x = 1540
                elif x > 6:
                    player_pot_x = 1540 + (x - 55)*(1540-800)/(55-6)
                else:
                    player_pot_x = 800
            else:
                if x <= 300:
                    player_pot_x = 1040
                else:
                    player_pot_x = 1040 + (x - 300)*(1697-1040)/40
            return int(player_pot_x), int(player_pot_y)
        #pydirectinput.keyDown('f')
        #pydirectinput.keyDown('w')
        #time.sleep(0.01)
        #print('green shoot')
        pydirectinput.keyDown('a', _pause=False)
        BEG_TIME = time.perf_counter()
        time.sleep(0.01)
        try:
            minimap_img = self.screen_cap.getminimap()
            ball_pos = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
            #goal_keeper_pos = self.screen_cap.detect_goalkeeper_pos(
            #        minimap_img, is_to_left=self.to_left, is_self=False)
        except:
            pydirectinput.keyUp('a', _pause=False)
            EC_move()
            #cv2.imwrite(f'tmp/bad_green_power.png', minimap_img)
            return 'get minimap error'
        if ball_pos is None:
            pydirectinput.keyUp('a', _pause=False)
            #pydirectinput.keyUp('w')
            EC_move()
            return 'not detect ball'
        player_pot = get_pos_map(ball_pos, self.to_left)
        #print('player_pot',player_pot)
            #point_x, point_y = self.screen_cap.find_palyer_pot()
            #with open('pos_log.txt','a+') as f:
            #    f.write('\t'.join([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])+'\n')
            #print([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])
        
        #print([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])
        pos_x, pos_y = ball_pos
        if pos_x > 180:
            pos_x = 350-pos_x
        angel = (100.0-pos_y)/pos_x
        
        #if random.random() > 0.5:
        direct_key = 'down'
        d_pos_y = abs(pos_y-115)
        dis = math.sqrt(pos_x*pos_x+0.9*d_pos_y*d_pos_y)
        """
        
        if (goal_keeper_pos and goal_keeper_pos[1] <= 100) or(not goal_keeper_pos and random.random() > 0.5):
            direct_key = 'down'
            d_pos_y = abs(pos_y-115)
            dis = math.sqrt(pos_x*pos_x+0.9*d_pos_y*d_pos_y)
        else:
            direct_key = 'up'
            d_pos_y = abs(pos_y-85)
            dis = math.sqrt(pos_x*pos_x+0.9*d_pos_y*d_pos_y)
        """
        DEL_TIME = time.perf_counter()-BEG_TIME
        #time.sleep(0.3-DEL_TIME)
        pydirectinput.keyDown(direct_key, _pause=False)
        #xxacxqxtime.sleep(0.32-DEL_TIME)
        #计算射门力量的时间
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            #delta_time = 0.4
            delta_time = 0.38
        else:
            delta_time = 0.16 + 0.22*(dis-50)/80
        if delta_time > DEL_TIME:
            if delta_time > 0.2:
                if 0.2 > DEL_TIME:
                    time.sleep(0.2-DEL_TIME)
                pydirectinput.keyUp(direct_key, _pause=False)
                DEL_TIME = time.perf_counter()-BEG_TIME
                if delta_time > DEL_TIME:
                    time.sleep(delta_time-DEL_TIME)
            else:
                time.sleep(delta_time-DEL_TIME)
                pydirectinput.keyUp(direct_key, _pause=False)
        else:
            pydirectinput.keyUp(direct_key, _pause=False)
        #Apydirectinput.keyUp('w')
        pydirectinput.keyUp('a', _pause=False)
        #pydirectinput.keyUp('f')
        time.sleep(0.14)
        img = self.screen_cap.getgreenshootmap(player_pot[0]-170, player_pot[1]-280)
        pos = self.screen_cap.get_green_shoot_pos(img)
        
        if pos is not None:
            power_img = self.screen_cap.getgreenshootpowermap(pos[0]+player_pot[0]-170-1-80, pos[1]+player_pot[1]-280-10)
            #检查
            time_delay = self.screen_cap.compute_power_delaytime(power_img)
            print('check0', time_delay, time.perf_counter(),  time.perf_counter()+time_delay, time_delay/0.005)
            if time_delay > 0.16:
                time_delay = -1
            for _ in range(20):
                if time_delay > 0:
                    break
                time.sleep(0.02)
                img = self.screen_cap.getgreenshootmap(player_pot[0]-170, player_pot[1]-280)
                pos = self.screen_cap.get_green_shoot_pos(img)
                if pos is None:
                    continue
                power_img = self.screen_cap.getgreenshootpowermap(pos[0]+player_pot[0]-170-1-80, pos[1]+player_pot[1]-280-10)
                #检查
                time_delay = self.screen_cap.compute_power_delaytime(power_img)
                if time_delay > 0.154:
                    print('check', time_delay, time.perf_counter(), time.perf_counter()+time_delay)
                    time_delay = -1
                    continue
                print('check', time_delay, time.perf_counter(),  time.perf_counter()+time_delay, time_delay/0.005)
            if time_delay <= 0:
                EC_move()
                cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
                cv2.imwrite('tmp/power.png', power_img)
            else:
                #cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
                #cv2.imwrite('tmp/power.png', power_img)
                time.sleep(time_delay)
                pydirectinput.keyDown('a', _pause=False)
                time.sleep(0.05)
                pydirectinput.keyUp('a', _pause=False)
            #cv2.imwrite('tmp/power'+str(random.randint(0, 10000))+'.png', power_img)
            #print('(x,y)', point_x, point_y)
            print('del time', DEL_TIME, 'delay',time_delay, direct_key, 'delta pos', time_delay/0.0050)
        else:
            EC_move()
            cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
            print('pos is None')
            return ''
        #print('pos',pos)
        print('ball_pos',ball_pos, dis, delta_time)
        #射门方式 射门位置 射门力量 球员方向 守门员位置
        return '\t'.join(['G', str(ball_pos), str(delta_time), str(direct)])   

    def _call_green_shoot_detect(self, direct):
        def get_pos_map(ball_pos, is_left):
            x, y = ball_pos
            
            #get player_pot_y
            if y < 15 or y > 185:
                return None
            if y < 50:
                player_pot_y = 163 + (50-y)*(307-163)/(50-15)
            elif y < 104:
                player_pot_y = 307 + (104-y)*(585-307)/(104-50)
            elif y < 145:
                player_pot_y = 585 + (145-y)*(752-585)/(145-104)
            else:
                player_pot_y = 752 + (186.5-y)*(900-752)/(186.5-145)
            #get player_pot_x
            if is_left:
                if x >= 55:
                    player_pot_x = 1540
                elif x > 6:
                    player_pot_x = 1540 + (x - 55)*(1540-800)/(55-6)
                else:
                    player_pot_x = 800
            else:
                if x <= 300:
                    player_pot_x = 1040
                else:
                    player_pot_x = 1040 + (x - 300)*(1697-1040)/40
            return int(player_pot_x), int(player_pot_y)
        #pydirectinput.keyDown('f')
        #pydirectinput.keyDown('w')
        #time.sleep(0.01)
        #print('green shoot')
        pydirectinput.keyDown('a')
        BEG_TIME = time.perf_counter()
        time.sleep(0.01)
        try:
            minimap_img = self.screen_cap.getminimap()
            ball_pos = self.screen_cap.detect_ball_pos(minimap_img, self.to_left)
            goal_keeper_pos = self.screen_cap.detect_goalkeeper_pos(
                    minimap_img, is_to_left=self.to_left, is_self=False)
        except:
            pydirectinput.keyUp('a')
            EC_move()
            #cv2.imwrite(f'tmp/bad_green_power.png', minimap_img)
            return 'get minimap error'
        if ball_pos is None:
            pydirectinput.keyUp('a')
            #pydirectinput.keyUp('w')
            EC_move()
            return 'not detect ball'
        player_pot = get_pos_map(ball_pos, self.to_left)
        #print('player_pot',player_pot)
            #point_x, point_y = self.screen_cap.find_palyer_pot()
            #with open('pos_log.txt','a+') as f:
            #    f.write('\t'.join([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])+'\n')
            #print([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])
        
        #print([str(self.to_left), str(point_x), str(point_y), str(ball_pos[0]), str(ball_pos[1])])
        pos_x, pos_y = ball_pos
        if pos_x > 180:
            pos_x = 350-pos_x
        angel = (100.0-pos_y)/pos_x
        
        #if random.random() > 0.5:
        if (goal_keeper_pos and goal_keeper_pos[1] <= 100) or(not goal_keeper_pos and random.random() > 0.5):
            direct_key = 'down'
            d_pos_y = abs(pos_y-115)
            dis = math.sqrt(pos_x*pos_x+0.9*d_pos_y*d_pos_y)
        else:
            direct_key = 'up'
            d_pos_y = abs(pos_y-85)
            dis = math.sqrt(pos_x*pos_x+0.9*d_pos_y*d_pos_y)
        DEL_TIME = time.perf_counter()-BEG_TIME
        #time.sleep(0.3-DEL_TIME)
        pydirectinput.keyDown(direct_key, _pause=False)
        #xxacxqxtime.sleep(0.32-DEL_TIME)
        #计算射门力量的时间
        if dis < 50:
            delta_time = 0.16
        elif dis > 130:
            #delta_time = 0.4
            delta_time = 0.38
        else:
            delta_time = 0.16 + 0.22*(dis-50)/80
        if delta_time > DEL_TIME:
            if delta_time > 0.2:
                if 0.2 > DEL_TIME:
                    time.sleep(0.2-DEL_TIME)
                pydirectinput.keyUp(direct_key, _pause=False)
                DEL_TIME = time.perf_counter()-BEG_TIME
                if delta_time > DEL_TIME:
                    time.sleep(delta_time-DEL_TIME)
            else:
                time.sleep(delta_time-DEL_TIME)
                pydirectinput.keyUp(direct_key, _pause=False)
        else:
            pydirectinput.keyUp(direct_key, _pause=False)
        #Apydirectinput.keyUp('w')
        pydirectinput.keyUp('a')
        #pydirectinput.keyUp('f')
        time.sleep(0.14)
        img = self.screen_cap.getgreenshootmap(player_pot[0]-170, player_pot[1]-280)
        pos = self.screen_cap.get_green_shoot_pos(img)
        
        if pos is not None:
            power_img = self.screen_cap.getgreenshootpowermap(pos[0]+player_pot[0]-170-1-80, pos[1]+player_pot[1]-280-10)
            #检查
            time_delay = self.screen_cap.compute_power_delaytime(power_img)
            if time_delay > 0.16:
                time_delay = -1
            for _ in range(10):
                if time_delay != -1:
                    break
                time.sleep(0.02)
                img = self.screen_cap.getgreenshootmap(player_pot[0]-170, player_pot[1]-280)
                pos = self.screen_cap.get_green_shoot_pos(img)
                if pos is None:
                    continue
                power_img = self.screen_cap.getgreenshootpowermap(pos[0]+player_pot[0]-170-1-80, pos[1]+player_pot[1]-280-10)
                #检查
                time_delay = self.screen_cap.compute_power_delaytime(power_img)
                if time_delay > 0.154:
                    time_delay = -1
                print('check', time_delay, time.perf_counter())
            if time_delay <= 0:
                EC_move()
                cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
                cv2.imwrite('tmp/power.png', power_img)
            else:
                #cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
                #cv2.imwrite('tmp/power.png', power_img)
                time.sleep(time_delay)
                pydirectinput.keyDown('a')
                time.sleep(0.05)
                pydirectinput.keyUp('a')
            #cv2.imwrite('tmp/power'+str(random.randint(0, 10000))+'.png', power_img)
            #print('(x,y)', point_x, point_y)
            print('del time', DEL_TIME, 'delay',time_delay, direct_key, 'delta pos', time_delay/0.0050)
        else:
            EC_move()
            cv2.imwrite(f'tmp/bad_green_power_{ball_pos[0]}_{ball_pos[1]}.png', img)
            print('pos is None')
            return ''
        #print('pos',pos)
        print('ball_pos',ball_pos, dis, delta_time, 'goal', goal_keeper_pos)
        #射门方式 射门位置 射门力量 球员方向 守门员位置
        return '\t'.join(['G', str(ball_pos), str(delta_time), str(direct), str(goal_keeper_pos)])
        
    def _call_green_shot(self):
        #for 2,2
        #for 4,1 38 22

        #pydirectinput.keyDown('f')
        #time.sleep(0.05)
        times=[]
        direct_key = 'down'
        if 0 != self.user32.GetAsyncKeyState(win32con.VK_UP):
            direct_key = 'up'
        elif 0 != self.user32.GetAsyncKeyState(win32con.VK_DOWN):
            direct_key = 'down'
        pydirectinput.keyDown('a')
        pydirectinput.keyDown(direct_key, _pause=False)
        times.append(time.perf_counter())
        winmm.timeBeginPeriod(1)
        time.sleep(0.27)
        winmm.timeEndPeriod(1)
        times.append(time.perf_counter())
        pydirectinput.keyUp(direct_key, _pause=False)
        pydirectinput.keyUp('a')
        times.append(time.perf_counter())
        winmm.timeBeginPeriod(1)
        time.sleep(0.358)
        winmm.timeEndPeriod(1)
        times.append(time.perf_counter())
        #pydirectinput.keyDown('a')
        #time.sleep(0.05)
        #pydirectinput.keyUp('a')
        #pydirectinput.keyUp('f')
        print(times[1]-times[0], times[3]-times[2], times[2]-times[1])

    def init_hotkeys_efootball(self):
        self.reg(key=(0, win32con.VK_NUMPAD0),
                 func=self._call_pure_shot, args=())  # num0键,射门
                 #func=self._call_green_shoot_detect, args=())  # num0键,射门
        self.reg(key=(0, vitual_keymap['Z']),
                 func=self._call_fake_shoot, args=())  # z键，假射
        self.reg(key=(0, win32con.VK_HOME),
                 func=self._call_exit, args=())  # end键
        self.reg(key=(0, win32con.VK_NUMPAD3),
                 #func=self._call_test_skill, args=())  # num1键
                 func=self.efootball_wanzi, args=())  # num1键
        self.reg(key=(0, win32con.VK_NUMPAD0),
                 func=self._call_green_shoot_detect_WITHOUT_keeper, args=())# num0键,射门

    def init_hotkeys(self):
        self.reg(key=(0, win32con.VK_NUMPAD0),
                 func=self._call_auto_smart_shoot, args=())  # num0键,射门
                 #func=self._call_green_shoot_detect, args=())  # num0键,射门
        #self.reg(key=(0, vitual_keymap['Z']),
        #         func=self._call_smart_auto_skillmove, args=())  # z键，假射
                 #func=self._call_strategy_skillmove, args=())  # z键，假射
        self.reg(key=(0, vitual_keymap['Z']),
                 func=self._call_fake_shoot, args=())  # z键，假射
        #self.reg(key=(0, vitual_keymap['Z']),
        #         func=self._call_far_shoot, args=())  # z键，假射
        #self.reg(key=(0, vitual_keymap['X']),
        #         func=self._call_smart_pass_new, args=())  # x键，传球
        self.reg(key=(0, vitual_keymap['B']),
                 func=self._call_test_skill, args=())  # x键，传球
        #self.reg(key=(0, vitual_keymap['V']),
        #         func=self._call_smart_change_player, args=())  # x键，传球
        self.reg(key=(0, win32con.VK_CAPITAL),
                 func=self._call_wdd_shoot, args=())  # capslock键，DD射门
        #self.reg(key=(0, win32con.VK_TAB),
        #         func=self._call_green_run, args=())  # capslock键，DD射门
        #self.reg(key=(0, win32con.MOD_ALT),
        #         func=self._call_wdd_shoot, args=())  # capslock键，DD射门
        #self.reg(key=(0, win32con.VK_SPACE),
        #         func=self._call_strategy_skillmove, args=())  # space键，boll roll
        # self.reg(key=(0, win32con.VK_DECIMAL), func=call_move, args=())  # end键
        self.reg(key=(0, win32con.VK_HOME),
                 func=self._call_exit, args=())  # end键
        #self.reg(key=(0, vitual_keymap['V']),
        #         func=self._call_ZD, args=())  # 绿射
        self.reg(key=(0, win32con.VK_NUMPAD3),
                 #func=self._call_test_skill, args=())  # num1键
                 func=self._call_Q_forward, args=())  # num1键
        self.reg(key=(0, win32con.VK_NUMPAD4),
                 func=self._call_to_left, args=())  # num4键
        self.reg(key=(0, win32con.VK_NUMPAD5),
                 func=self._record_out, args=())  # num4键
        self.reg(key=(0, win32con.VK_NUMPAD6),
                 func=self._call_to_right, args=())  # num6键
        self.reg(key=(0, win32con.VK_NUMPAD7),
                 func=self._record_less, args=())  # num7键
        self.reg(key=(0, win32con.VK_NUMPAD8),
                 func=self._record_ok, args=())  # num8键
        self.reg(key=(0, win32con.VK_NUMPAD9),
                 func=self._record_more, args=())  # num9键
        self.reg(key=(0, win32con.VK_NUMPAD2),
                 func=self._record_in, args=())  # num9键

        #self.reg(key=(0, win32con.SB_PAGEDOWN),
        #         func=self._call_press, args=())  # TAB键
        # self.reg(key=(win32con.MOD_CONTROL, win32con.VK_UP), func=self._call_goal_keeper_move, args=('up'))  # ctrl键
        # self.reg(key=(win32con.MOD_CONTROL, win32con.VK_DOWN), func=self._call_goal_keeper_move, args=('down'))  # ctrl键
        # self.reg(key=(win32con.VK_CONTROL, win32con.VK_DOWN), func=self._call_goal_keeper_move, args=('down'))  # ctrl键
        #self.reg(key=(0, vitual_keymap['R']), func=self._call_qw, args=())  # num9键
        """
        增加3个花式快捷键, 自动判断花式变化方向
        - 三触转身 end in32con.VK_END
        - 牛尾巴 del
        - 马萨回旋 pagedown
        """
        self.reg(key=(0, win32con.VK_END),
                 func=self._call_strategy_skillmove_tritouch_turn, args=())  # END
        self.reg(key=(0, win32con.VK_DELETE),
                 func=self._call_strategy_skillmove_marseille_slalom, args=())  # DEL
        self.reg(key=(0, 34),
                 func=self._call_strategy_skillmove_marseille_slalom, args=())  # DEL
    def close(self):
        try:
            self.unregist_keyboard_hooker()
            self.log_file.close()
            self.skill_log_file.close()
            self.pass_log_file.close()
            self.smart_pass_log_file.close()
            self.change_player_log_file.close()
            self.screen_cap.close()
        except:
            pass
        print('close')


def listen_keyboard(hotkey):
    # hotkey.regist_keyboard_hooker(keyboard_listener)
    hotkey.regist_keyboard_hooker(hotkey._keyboard_listener)
    print('listen_keyboard end')


if __name__ == '__main__':
    hotkey = Hotkey()
    hotkey.init_hotkeys()
    #hotkey.init_hotkeys_efootball()
    t = Thread(target=listen_keyboard, name='listener', args=(hotkey,), daemon=True)
    t.start()
    #hotkey.regist_keyboard_hooker(keyboard_listener)
    hotkey.tid = t.ident
    print('begin run hot keys')
    hotkey.run()
    print('end run hot keys')
    hotkey.close()
