from re import X
import sys
import math
import pydirectinput
import win32con
import win32gui
import win32ui
import win32api
import win32process
import ctypes
import ctypes.wintypes
from threading import Thread, activeCount, enumerate
import time
import cv2
import numpy as np
#import easyocr
import glob
#import numba
from football.skill_move import detect_direct_safe_space

#from cap import get_minimap
#@numba.jit(nopython=True)
def get_all_pos(res):
    N,M = res.shape
    #print('shape', res.shape)
    result_list = []
    for i in range(N):
        for j in range(M):
            cur = res[i][j]
            if cur < 0.18:
                if len(result_list) == 0:
                    result_list.append((i, j, cur))
                else:
                    i_l,j_l,s = result_list[-1]
                    if abs(i-i_l) + abs(j-j_l) <= 6:
                        if s > cur:
                            result_list[-1] = (i,j, cur)
                    else:
                        result_list.append((i, j, cur))
    #if len(result_list) == 0:
    #    return None
    final_result_list = []
    result_list = sorted(result_list, key=lambda x:(int(x[1]/4), int(x[0]/4)))
    final_result_list.append(result_list[0])
    for r in result_list[1:]:
        i_l,j_l,s = final_result_list[-1]
        i,j,cur = r
        if cur > 0.1 and 92 <= i <= 96 and 170 <= j <= 174:
            continue
        if abs(i-i_l) + abs(j-j_l) <= 6:
            if s > cur:
                final_result_list[-1] = (i,j, cur)
        else:
            final_result_list.append((i, j, cur))
    return final_result_list

def sub_frame(frame, box):
    # return frame[box[0]:box[0]+box[2], box[1]:box[1]+box[3]]
    return frame[box[1]:box[1]+box[3], box[0]:box[0]+box[2]]

class ScreenCap(object):
    def __init__(self) -> None:
        self.ball_template = cv2.imread('ball_cross.png')
        self.ball_mask = cv2.imread('ball_cross_mask.png')
        self.hWnd = win32gui.FindWindow("FIFAKC", None) 
        self.hWndDC = win32gui.GetWindowDC(self.hWnd)
        self.player_template = cv2.imread('pic/player_pot_red.PNG')
        self.player_mask = cv2.imread('pic/player_pot_red_mask.PNG')
        self.green_power_template = cv2.imread('pic/green_power_right.png')
        self.pos_power_template = cv2.imread('pic/power_pos.png')
        # 创建设备描述表
        self.mfcDC = win32ui.CreateDCFromHandle(self.hWndDC)
        # 创建内存设备描述表
        self.saveDC = self.mfcDC.CreateCompatibleDC()
        # 创建位图对象准备保存图片
        self.green_shoot_box = (460, 660) 
        #self.full_box = (2048, 1280)
        self.full_box = (2048, 1180)
        self.saveBitMap_full = win32ui.CreateBitmap()
        self.saveBitMap_full.CreateCompatibleBitmap(self.mfcDC, 2048, 1180)
        self.saveBitMap_shoot = win32ui.CreateBitmap()
        self.saveBitMap_shoot.CreateCompatibleBitmap(self.mfcDC, 460, 660)
        self.saveBitMap_shoot_power = win32ui.CreateBitmap()
        self.saveBitMap_shoot_power.CreateCompatibleBitmap(self.mfcDC, 82*2, 7*4)
        self.minimap_box = (360, 200)# width, height
        #self.minimap_box = (2560, 1440)# for test
        self.saveBitMap_minimap = win32ui.CreateBitmap()
        self.saveBitMap_minimap.CreateCompatibleBitmap(self.mfcDC, self.minimap_box[0], self.minimap_box[1])
        self.player_box = (330, 45)
        self.saveBitMap_player = win32ui.CreateBitmap()
        self.saveBitMap_player.CreateCompatibleBitmap(self.mfcDC, self.player_box[0], self.player_box[1])
        self.status_box = (200, 35)
        self.saveBitMap_status = win32ui.CreateBitmap()
        self.saveBitMap_status.CreateCompatibleBitmap(self.mfcDC, self.status_box[0], self.status_box[1])
        self.left_palyer_pos = (240, 1255)
        self.right_palyer_pos = (1955, 1255)
        self.left_penalty_area = (4, 72, 25, 54)
        #self.right_penalty_area = (314, 72, 40, 54)
        self.right_penalty_area = (329, 72, 25, 54)
        self.left_press_logo = (240, 1198)
        self.right_press_logo = (1955, 1198)
        #self.ocr = easyocr.Reader(['en','ch_sim'])
        self.self_playpoint_img = None
        self.competitor_playpoint_img = None
        #上下门柱
        self.top_goalmouth = [0, 72]
        self.bottom_goalmouth = [0, 72+54]

        self.last_ball_pos = [None, 0] # pos, time_stamp

        self.self_play_tpl = cv2.imread('pic/self_player.png')
        self.oppo_play_tpl = cv2.imread('pic/goal_keeper_red.png')
        # init get_ball_pos
        get_all_pos(np.random.random((189, 349)))
        get_all_pos(np.random.random((190, 350)))

    def in_color(self, point, color):
        if abs(point[0]-color[0]) < 10 and abs(point[1]-color[1]) < 10 and abs(point[2]-color[2]) < 10:
            return True
        return False
    
    def find_all_players(self, minimap):
        
        BEG_TIME = time.perf_counter()
        res = cv2.matchTemplate(minimap, self.self_play_tpl, method=cv2.TM_SQDIFF_NORMED)
        #print('matchTemplate time', time.perf_counter() - BEG_TIME)
        BEG_TIME = time.perf_counter()
        self_players = get_all_pos(res)
        #print('get_all_pos time', time.perf_counter() - BEG_TIME)
        res = cv2.matchTemplate(minimap, self.oppo_play_tpl, method=cv2.TM_SQDIFF_NORMED)
        oppo_players = get_all_pos(res)
        return self_players, oppo_players
    
    def space_by_ball_pos(self, ball_pos, delta=40):
        W, H = self.minimap_box
        if ball_pos is None:
            return None
        w, h = ball_pos
        direct_set = [100 for _ in range(8)]
        if h <= delta:
            direct_set[7] = min(h*1.4, direct_set[7])
            direct_set[0] = min(h, direct_set[0])
            direct_set[1] = min(h*1.4, direct_set[1])
        elif H - h <= delta:
            #direct_set -= set([3,4,5])
            dis = H - h
            direct_set[3] = min(dis*1.4, direct_set[3])
            direct_set[4] = min(dis, direct_set[4])
            direct_set[5] = min(dis*1.4, direct_set[5])
        if w <= delta: 
            #direct_set -= set([7,6,5])
            direct_set[7] = min(w*1.4, direct_set[7])
            direct_set[6] = min(w, direct_set[6])
            direct_set[5] = min(w*1.4, direct_set[5])
        elif W - w <= delta:
            #direct_set -= set([1,2,3])
            dis = W - w
            direct_set[3] = min(dis*1.4, direct_set[3])
            direct_set[2] = min(dis, direct_set[2])
            direct_set[1] = min(dis*1.4, direct_set[1])
        return direct_set

    def update_safe_space(self, to_left):
        """
        检查ball pos，并且计算出来safe space
        """
        minimap_img = self.getminimap()
        timestamp = time.perf_counter()
        ball_pos = self.detect_ball_pos(minimap_img, to_left)
        direct_set = self.space_by_ball_pos(ball_pos, delta=40)
        ball_pos_img = sub_frame(minimap_img, (ball_pos[0]-20, ball_pos[1]-20, 40, 40))
        ball_pos_img_ = cv2.cvtColor(ball_pos_img, cv2.COLOR_BGR2HLS)
        result_space = detect_direct_safe_space(ball_pos_img_, direct_set)
        return result_space, ball_pos_img, timestamp, minimap_img, ball_pos
        
    def get_press_status(self, is_left=True):
        #area_box = self.right_press_logo
        if is_left:
            print('left')
            area_box = self.left_palyer_pos
        else:
            print('right')
            area_box = self.right_palyer_pos
        img = self.get_status_img(is_left)
        cv2.imwrite('c.png', img)
        #[58 82 26] 是处在高压状态
        print(img[0][0], type(img[0][0]))
        return self.in_color(img[0][0], (21, 21, 50))

    def get_player_img(self, is_to_left):
        if is_to_left:
            pos = self.right_palyer_pos
        else:
            pos = self.left_palyer_pos
        self.saveDC.SelectObject(self.saveBitMap_player)
        self.saveDC.BitBlt((0, 0), self.player_box, self.mfcDC, pos, win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_player.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.player_box[1], self.player_box[0], 4)
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        return img_rgb

    def get_status_img(self, is_to_left=True):
        if is_to_left:
            pos = self.left_press_logo
        else:
            pos = self.right_press_logo
        self.saveDC.SelectObject(self.saveBitMap_status)
        self.saveDC.BitBlt((0, 0), self.status_box, self.mfcDC, pos, win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_status.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.status_box[1], self.status_box[0], 4)
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        return img_rgb
    
    def recognize_playername(self, img):
        result = self.ocr.readtext(img)
        return '|'.join([r[1] for r in result])

    def get_play_name(self, is_to_left):
        if is_to_left:
            pos = self.left_palyer_pos
        else:
            pos = self.right_palyer_pos
        self.saveDC.SelectObject(self.saveBitMap_player)
        self.saveDC.BitBlt((0, 0), self.player_box, self.mfcDC, (1110, 1140), win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_player.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.player_box[1], self.player_box[0], 4)
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        result = self.ocr.readtext(img_rgb)
        return '|'.join([r[1] for r in result])


    def getminimap(self):
        self.saveDC.SelectObject(self.saveBitMap_minimap)
        self.saveDC.BitBlt((0, 0), self.minimap_box, self.mfcDC, (1110, 1140), win32con.SRCCOPY)
        #self.saveDC.BitBlt((0, 0), self.minimap_box, self.mfcDC, (0, 0), win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_minimap.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.minimap_box[1], self.minimap_box[0], 4)
        #x=cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        minimap_img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return minimap_img
    
    def getgreenshootmap(self, point_x, point_y):
        self.saveDC.SelectObject(self.saveBitMap_shoot)
        self.saveDC.BitBlt((0, 0), self.green_shoot_box, self.mfcDC, (point_x, point_y), win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_shoot.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.green_shoot_box[1], self.green_shoot_box[0], 4)
        #x=cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        minimap_img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return minimap_img
    
    def getgreenshootpowermap(self, point_x, point_y):
        self.saveDC.SelectObject(self.saveBitMap_shoot_power)
        self.saveDC.BitBlt((0, 0), (82*2, 7*4), self.mfcDC, (point_x, point_y), win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_shoot_power.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (7*4, 82*2, 4)
        #x=cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        minimap_img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        return minimap_img
    
    def compute_power_delaytime(self, img):
        res = cv2.matchTemplate(img, self.green_power_template,
                                method=cv2.TM_CCORR_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.85:
            print("no power", max_val)
            return -1
        top_left = max_loc
        left_ref = top_left[0]

        res = cv2.matchTemplate(img, self.pos_power_template,
                                    method=cv2.TM_CCORR_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.90:
            print("no power point", max_val)
            return -2
        top_left = max_loc
        left_pos = top_left[0]
        delta_dis = left_ref-left_pos#+2
        if delta_dis <= 20:
            delta_dis = max(0, delta_dis - 2)
        return delta_dis*0.0050
    
    def find_palyer_pot(self):
        self.saveDC.SelectObject(self.saveBitMap_full)
        self.saveDC.BitBlt((0, 0), self.full_box, self.mfcDC, (0, 50), win32con.SRCCOPY)
        signedIntsArray = self.saveBitMap_full.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (self.full_box[1], self.full_box[0], 4)
        #x=cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
        minimap_img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        res = cv2.matchTemplate(minimap_img, self.player_template,
                                method=cv2.TM_CCORR_NORMED, mask=self.player_mask)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.85:
            print([max_loc[0]+1024-500, max_loc[1]+100], max_val)
            return None
        return [max_loc[0]+8, max_loc[1]+9+50]


    def get_green_shoot_pos(self, img):
        res = cv2.matchTemplate(img, self.green_power_template,
                                method=cv2.TM_CCORR_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.85:
            return None
        return [max_loc[0], max_loc[1]]
    
    def update_ball_pos(self, minimap_img, last_ball_pos):
        x, y = last_ball_pos
        BASE=60
        b_x = max(x-BASE,0)
        b_y = max(y-BASE,0)
        sub_minimap_img = minimap_img[b_y:y+BASE,b_x:x+BASE,:]
        #sub_minimap_img = minimap_img
        #print(sub_minimap_img.shape)
        res = cv2.matchTemplate(sub_minimap_img, self.ball_template,
                                method=cv2.TM_CCORR_NORMED, mask=self.ball_mask)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.85:
            if max_val > 0.74:
                print('max_val', max_val, max_loc[0]+11)
            #print('not detect ball')
            return None
        return [max_loc[0]+11+b_x, max_loc[1]+11+b_y]
    

    def get_ball_speed_pos(self, delta_time=0.06):
        BEG_TIME = time.perf_counter()
        minimap_img = self.getminimap()
        res = cv2.matchTemplate(minimap_img, self.ball_template,
                                method=cv2.TM_CCORR_NORMED, mask=self.ball_mask)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        #print('max_val',max_val)
        if max_val < 0.85:
            #if max_val > 0.74:
            #    print('max_val', max_val, max_loc[0]+11)
            return None
        ball_pos_first = [max_loc[0]+11, max_loc[1]+11]
        #delta_time = time.perf_counter() - BEG_TIME
        time.sleep(delta_time-(time.perf_counter() - BEG_TIME))
        minimap_img = self.getminimap()
        ball_pos_second = self.update_ball_pos(minimap_img, ball_pos_first)
        return [(ball_pos_second[0]-ball_pos_first[0])/delta_time, (ball_pos_second[1]-ball_pos_first[1])/delta_time], ball_pos_second, minimap_img

    def get_ball_speed_pos_with_all_players(self, delta_time=0.06):
        BEG_TIME = time.perf_counter()
        minimap_img = self.getminimap()
        res = cv2.matchTemplate(minimap_img, self.ball_template,
                                method=cv2.TM_CCORR_NORMED, mask=self.ball_mask)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        #print('max_val',max_val)
        if max_val < 0.85:
            #if max_val > 0.74:
            #    print('max_val', max_val, max_loc[0]+11)
            return None
        ball_pos_first = [max_loc[0]+11, max_loc[1]+11]
        #delta_time = time.perf_counter() - BEG_TIME
        sleep_time = delta_time-(time.perf_counter() - BEG_TIME)
        if sleep_time > 0:
            time.sleep(sleep_time)
        #print('sleep time', sleep_time)
        BEG_TIME = time.perf_counter()
        minimap_img1 = self.getminimap()
        ball_pos_second = self.update_ball_pos(minimap_img1, ball_pos_first)
        #print('update_ball_pos time', time.perf_counter() - BEG_TIME)
        BEG_TIME = time.perf_counter()
        self_players, oppo_players = self.find_all_players(minimap_img1)
        #print('find_all_players time', time.perf_counter() - BEG_TIME)
        return [(ball_pos_second[0]-ball_pos_first[0])/delta_time, (ball_pos_second[1]-ball_pos_first[1])/delta_time], ball_pos_second, minimap_img, self_players, oppo_players

    def detect_ball_pos(self, minimap_img, is_left=True):
        #def find_max_loc(res):
        #    N,M = res.shape
        #    for i in 
        TIME = time.perf_counter()
        if self.last_ball_pos[0] is not None and TIME - self.last_ball_pos[1] <= 2.9:
            ball_pos = self.update_ball_pos(minimap_img, self.last_ball_pos[0])
            self.last_ball_pos = [ball_pos, TIME]
            return ball_pos
        #w,h,_ = minimap_img.shape
        #print('shape',w,h)
        if is_left:
            sub_minimap_img = minimap_img[:,:160,:]
        else:
            sub_minimap_img = minimap_img[:,200:,:]
        #sub_minimap_img = minimap_img
        #print(sub_minimap_img.shape)
        res = cv2.matchTemplate(sub_minimap_img, self.ball_template,
                                method=cv2.TM_CCORR_NORMED, mask=self.ball_mask)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
        #print('max_val',max_val)
        #if max_val < 0.85:
        if max_val < 0.67:
            if max_val > 0.74:
                print('max_val', max_val, max_loc[0]+11)
            print('not detect ball value', max_val)
            return None
        #return (max_loc[0]+11, max_loc[1]+11)
        if is_left:
            ball_pos = [max_loc[0]+11, max_loc[1]+11]
        else:
            #print('return right')
            ball_pos = [max_loc[0]+11+200, max_loc[1]+11]
        self.last_ball_pos = [ball_pos, TIME]
        return ball_pos

    def _compute_angel(self, lineA, lineB):
        xA = lineA[0][0] - lineA[1][0]
        yA = lineA[0][1] - lineA[1][1]
        xB = lineB[0][0] - lineB[1][0]
        yB = lineB[0][1] - lineB[1][1]
        inner_prod = xA*xB+yA*yB
        norm_len = math.sqrt(xA*xA+yA*yA) * math.sqrt(xB*xB+yB*yB)
        return  inner_prod / norm_len
    
    def compute_shoot_angel(self, goalkeeper_pos, ball_pos):
        def to_degree(x):
            return int(math.acos(x)*90/1.5707963267948966*100)/100.0
        if goalkeeper_pos is None:
            return None
        bias=12
        print('ball_pos', ball_pos, 'goalkeep', goalkeeper_pos, 'top', self.top_goalmouth, 'bottom', self.bottom_goalmouth)
        line_top = (ball_pos, self.top_goalmouth)
        line_keeper = (ball_pos, goalkeeper_pos)
        line_keeper_top = (ball_pos, (goalkeeper_pos[0], goalkeeper_pos[1] - bias))
        line_keeper_bottom = (ball_pos, (goalkeeper_pos[0], goalkeeper_pos[1] + bias))
        line_bottom = (ball_pos, self.bottom_goalmouth)
        angel_up = self._compute_angel(line_top, line_keeper_top)
        angel_up_org = self._compute_angel(line_top, line_keeper)
        angel_down = self._compute_angel(line_bottom, line_keeper_bottom)
        angel_down_org = self._compute_angel(line_bottom, line_keeper)
        print(to_degree(angel_up), '(', to_degree(angel_up_org), ')', to_degree(angel_down), '(', to_degree(angel_down_org) ,')')
        return (angel_up, angel_down)

    def detect_goalkeeper_pos(self, minimap_img, is_to_left=True, is_self=False):
        """
        获取守门员的位置信息
        """
        #print('detect goalkeeper')
        if not is_self:
            if is_to_left:
                img = sub_frame(minimap_img, self.left_penalty_area)
            else:
                img = sub_frame(minimap_img, self.right_penalty_area)
            if self.competitor_playpoint_img is None:
                try:
                    self.competitor_playpoint_img, pos = self._init_goalkeeper(img)
                except:
                    return None
                if pos is None:
                    return None

            else:
                res = cv2.matchTemplate(img, self.competitor_playpoint_img, method=cv2.TM_CCORR_NORMED)
                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
                if max_val > 0.92:
                    pos = [max_loc[0]+5, max_loc[1]+5]
                else:
                    print('goalkeeper max_val', max_val, [max_loc[0]+5, max_loc[1]+5+72])
                    return None
            # 规范化pos,转化为绝对坐标
            pos[1] = pos[1] + 72
            if not is_to_left:
                pos[0] = 25 - pos[0]
            #print('pos', pos)
            return pos 

    def _init_goalkeeper(self, img):
        #img = cv2.imread('111_01.png') 
        #cv2.imwrite('111.png', img)
        is_find_goalkeep = False
        print('init goal keeper')
        for pic_path in glob.glob('pic/*.png'):
            template = cv2.imread(pic_path)
            res = cv2.matchTemplate(img, template, method=cv2.TM_CCORR_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
            print('for pic_path', pic_path, 'max_val', max_val)
            if max_val > 0.92:
                is_find_goalkeep = True
                print('find goal keeper', pic_path)
                break
        if is_find_goalkeep:
            return template, [max_loc[0]+5, max_loc[1]+5]
        else:
            print('not find')
            cv2.imwrite('111.png', img)
            return None,None

    def close(self):
        # 内存释放
        win32gui.DeleteObject(self.saveBitMap_minimap.GetHandle())
        win32gui.DeleteObject(self.saveBitMap_player.GetHandle())
        self.saveDC.DeleteDC()
        self.mfcDC.DeleteDC()
        win32gui.ReleaseDC(self.hWnd, self.hWndDC)

if __name__ == '__main__':
    screen_cap = ScreenCap()
    minimap_img = screen_cap.get_minimap()
    tem, pos = screen_cap._init_goalkeeper(minimap_img)