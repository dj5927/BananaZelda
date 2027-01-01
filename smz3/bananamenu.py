"""BananaOS-style local pause/settings panel for the native Zelda port.
Uses the Companion's existing lower LCD and emulator command bridge. No
RetroArch frontend menu, firmware UI process, global config or DRM takeover.
"""
import json
import os
from pathlib import Path
import tempfile
import time
from . import emu, hotkeys, ui, native_msu

# BananaOS compactStandaloneHeader/COMPACT_LIST_Y/COMPACT_ROW_H palette.
BG, FRAME, BAND = '#17161c','#0b0a0d','#2e2b33'
PANEL, BUBBLE, BUBBLE_BAND, LINE = '#17161c','#191820','#38333b','#8a8374'
INK, MUTED, PICK, PICK_INK, ACCENT = '#f1ede2','#a39d8e','#ffd23f','#241c0c','#ffd23f'
VIEWS = ('auto','4:3','5:3','16:9')
VIEW_LABELS = {'auto':'자동','4:3':'4:3','5:3':'와이드 5:3','16:9':'와이드 16:9'}
ADJUSTABLE = {'slot','fast','view','shader','fps','mute','msu'}
DEFAULT = {'view':'auto','shader':'','fps':False,'muted':False}

class BananaMenu:
    def __init__(self, app):
        self.app=app;self.opened=False;self.page='quick';self.row=0
        self.was_paused=False;self.confirm=None;self.confirm_row=0
        self.path=Path(app.folder)/'banana-menu.json';self.prefs=dict(DEFAULT)
        try:
            data=json.loads(self.path.read_text(encoding='utf8'))
            if isinstance(data,dict):
                if data.get('view') in VIEWS:self.prefs['view']=data['view']
                if data.get('shader') in [p for _,p in app.available_shaders]:self.prefs['shader']=data['shader']
                for k in ('fps','muted'):
                    if type(data.get(k)) is bool:self.prefs[k]=data[k]
        except (OSError,ValueError):pass
        self.blocked=set()
        app.shader=next((i for i,(_,p) in enumerate(app.available_shaders) if p==self.prefs['shader']),0)

    def persist(self):
        tmp=None
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=self.path.parent,prefix='.menu-',delete=False) as f:
                tmp=Path(f.name);json.dump(self.prefs,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        except OSError:
            self.app.toast('설정 저장 실패')
        finally:
            if tmp is not None:
                try:tmp.unlink(missing_ok=True)
                except OSError:pass

    def launch_options(self):
        return dict(native_view=self.prefs['view'],native_shader=self.prefs['shader'],
                    native_fps=self.prefs['fps'],native_muted=self.prefs['muted'])

    def open(self):
        if self.opened:return
        a=self.app
        self.opened=True;self.page='quick';self.row=0;self.confirm=None
        self.blocked=set(a.hotkeys.down)
        a.hotkeys.clear();a.f_tap=False
        try:
            a.backend.menu_capture(True)
            self.was_paused=a.emu.set_paused(True)
        except (OSError,emu.EmuError):
            # Never let an unpaused session receive the menu's buttons.
            self.opened=False;a.backend.menu_capture(False)
            a.toast('메뉴 열기 실패: 일시정지 확인 필요')
            return
        a.touch=None

    def close(self):
        if not self.opened:return
        a=self.app
        try:
            # F is the sole gameplay pause/menu control. Closing it must
            # resume the real core even if the first launch was pre-paused.
            a.emu.set_paused(False)
        except (OSError,emu.EmuError):
            a.toast('게임 재개 확인 실패');return
        self.opened=False;self.confirm=None;self.blocked.clear();a.hotkeys.clear();a.f_tap=False
        a.touch=None;a.backend.menu_capture(False)

    def change_page(self,page):
        self.page=page;self.row=0;self.confirm=None

    def rows(self):
        a=self.app
        if self.page=='quick':return [
            ('resume','게임 계속','','게임으로 돌아갑니다.'),
            ('slot','상태 슬롯',str(a.emu.slot),'← → 로 저장 슬롯을 선택합니다.'),
            ('save','상태 저장',f'슬롯 {a.emu.slot}','현재 게임 상태를 저장합니다.'),
            ('load','상태 불러오기',f'슬롯 {a.emu.slot}','저장된 상태를 불러옵니다.'),
            ('fast','배속','켜짐' if a.emu.fast else '꺼짐','F+R2 배속 전환'),
            ('settings','게임 설정','›','화면, 소리, 단축키 설정'),
            ('reset','게임 재시작','','저장하지 않은 진행은 사라집니다.'),
            ('quit','게임 종료','','바나나 런처로 돌아갑니다.')]
        if self.page=='settings':
            shader=next((label for label,path in a.available_shaders if path==self.prefs['shader']),'None')
            return [('view','화면 비율 (다음 실행)',VIEW_LABELS[self.prefs['view']],'← → 로 선택, 다음 게임 실행부터 적용됩니다.'),
                ('shader','화면 필터','없음' if shader=='None' else shader,'← → 로 사용 가능한 화면 필터를 변경합니다.'),
                ('fps','FPS 표시','켜짐' if self.prefs['fps'] else '꺼짐','하단에 실제 게임 FPS를 표시합니다.'),
                ('mute','음소거','켜짐' if self.prefs['muted'] else '꺼짐','게임 소리를 끄거나 켭니다.'),
                *([('msu','배경음악 (다음 실행)','MSU-1' if native_msu.read_mode(a.msu_pref) else '원본','MSU-1 음원 미설치 시 배경음악이 나오지 않습니다.')] if getattr(a,'msu_pref',None) else []),
                ('screenshot','스크린샷','','현재 게임 화면을 저장합니다.'),
                ('keys','단축키 정보','›','F키 조합을 확인합니다.'),
                ('back','뒤로','','빠른 메뉴로 돌아갑니다.')]
        return [('info','F','메뉴 열기 / 닫기','F를 단독으로 눌렀다 떼면 메뉴가 열립니다.'),
            ('info','F+R1','상태 저장',''),('info','F+L1','상태 불러오기',''),('info','F+R2','배속',''),
            ('info','F+← / →','슬롯 변경',''),('info','F+START','게임 종료',''),('info','오른쪽 스틱 ← / →','하단 탭 전환','지도 · 아이템 · 설정'),('back','뒤로','','')]

    def toggle_fps(self):
        self.prefs['fps']=not self.prefs['fps'];self.app.frame_rate.reset();self.persist()

    def toggle_shader(self,delta=1):
        choices=self.app.available_shaders
        if not choices:return
        i=next((i for i,(_,p) in enumerate(choices) if p==self.prefs['shader']),0)
        i=(i+delta)%len(choices);self.prefs['shader']=choices[i][1]
        self.app.shader=i;self.app.emu.set_shader(choices[i][1]);self.persist()

    def activate(self,delta=1):
        a=self.app;key=self.rows()[self.row][0]
        if key=='resume':self.close()
        elif key=='slot':a.emu.set_slot(a.emu.slot+delta)
        elif key=='save':a.action('save')
        elif key in ('load','reset','quit'):
            self.confirm=key;self.confirm_row=0
        elif key=='fast':a.action('fast')
        elif key=='settings':self.change_page('settings')
        elif key=='view':
            self.prefs['view']=VIEWS[(VIEWS.index(self.prefs['view'])+delta)%len(VIEWS)];self.persist()
        elif key=='shader':self.toggle_shader(delta)
        elif key=='fps':self.toggle_fps()
        elif key=='mute':a.emu.press('MUTE');self.prefs['muted']=not self.prefs['muted'];self.persist()
        elif key=='msu':
            try:
                native_msu.save_mode(a.msu_pref,not native_msu.read_mode(a.msu_pref))
                a.toast('다음 실행부터 적용됩니다.')
            except OSError:a.toast('설정 저장 실패')
        elif key=='screenshot':a.action('screenshot')
        elif key=='keys':self.change_page('keys')
        elif key=='back':self.back()

    def back(self):
        if self.confirm:self.confirm=None;return
        if self.page=='keys':self.change_page('settings')
        elif self.page=='settings':self.change_page('quick')
        else:self.close()

    def confirm_action(self):
        key=self.confirm;self.confirm=None
        if not self.confirm_row:return
        if key=='load':self.app.action('load')
        elif key=='reset':self.app.emu.reset();self.close()
        elif key=='quit':self.app.quit=True

    def key(self,code,pressed):
        if not pressed:self.blocked.discard(code);return
        if code in self.blocked:return
        if code==hotkeys.F:self.close();return
        if code in (304,309):self.back();return
        if self.confirm:
            if code in (544,545,546,547):self.confirm_row=1-self.confirm_row
            elif code in (305,315):self.confirm_action()
            return
        if code==315:self.close();return
        if code==544:self.row=(self.row-1)%len(self.rows())
        elif code==545:self.row=(self.row+1)%len(self.rows())
        elif code in (546,547):
            if self.rows()[self.row][0] in ADJUSTABLE:self.activate(-1 if code==546 else 1)
        elif code==305:self.activate()

    def select(self,row,delta=1):
        self.row=row;self.activate(delta)

    @staticmethod
    def box(c,x,y,w,h,selected=False):
        c.rect(x,y,w,h,LINE if selected else FRAME,5)
        c.rect(x+2,y+2,w-4,h-4,(('#ffe17a',PICK) if selected else (BUBBLE_BAND,BUBBLE)),3)

    def draw(self,c):
        # Actual BananaOS compact menu coordinate rhythm and dark palette.
        c.rect(0,0,640,480,FRAME);c.rect(3,3,634,474,BG,6)
        self.box(c,16,10,608,43);c.mid(30,10,43,'젤다의 전설',21,INK,1,room=340)
        c.mid(610,10,43,'BANANA',17,MUTED,1,'r')
        labels={'quick':'일시정지','settings':'게임 설정','keys':'단축키 정보'}
        self.box(c,16,62,146,34,True);c.mid(89,62,34,labels[self.page],17,PICK_INK,1,'c')
        c.mid(620,62,34,'F+R2 배속',17,ACCENT,1,'r')
        if self.confirm:
            text={'load':'선택한 상태를 불러올까요?','reset':'게임을 다시 시작할까요?','quit':'게임을 종료할까요?'}[self.confirm]
            c.text(32,126,text,24,INK,1);c.text(32,166,'저장하지 않은 진행은 사라질 수 있습니다.',17,MUTED)
            for i,label in enumerate(('취소','확인')):
                x=16+i*308;self.box(c,x,290,300,54,self.confirm_row==i)
                c.mid(x+150,290,54,label,21,PICK_INK if self.confirm_row==i else INK,1,'c')
                c.hit('confirm'+str(i),x,290,300,54,lambda i=i:(setattr(self,'confirm_row',i),self.confirm_action()))
        else:
            rows=self.rows()
            for i,(key,label,value,_) in enumerate(rows):
                y=106+i*34;on=i==self.row;self.box(c,16,y,608,31,on)
                c.mid(34,y,31,label,19,PICK_INK if on else INK,int(on),room=290)
                ink=PICK_INK if on else ACCENT
                if self.page!='keys' or label=='뒤로':c.hit('row'+str(i),16,y,608,31,lambda i=i:self.select(i))
                if key in ADJUSTABLE:
                    c.mid(354,y,31,'<',17,ink,1,'c');c.mid(480,y,31,value,17,ink,int(on),'c',room=204)
                    c.mid(600,y,31,'>',17,ink,1,'c')
                    c.hit('prev'+str(i),330,y,50,31,lambda i=i:self.select(i,-1))
                    c.hit('next'+str(i),574,y,50,31,lambda i=i:self.select(i,1))
                else:c.mid(604,y,31,value,17,ink,int(on),'r',room=260)
            self.box(c,16,382,608,37);hint=rows[self.row][3] or 'F+R2 배속 · B 뒤로'
            if self.app.notice_until>time.monotonic():hint=self.app.notice
            c.mid(29,382,37,hint,16,MUTED,room=580)
        self.box(c,16,431,194,36);c.mid(113,431,36,'B  뒤로',17,INK,1,'c');c.hit('back',16,431,194,36,self.back)
        self.box(c,430,431,194,36);c.mid(527,431,36,'F  게임 계속',17,INK,1,'c');c.hit('resume',430,431,194,36,self.close)