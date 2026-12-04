from __future__ import annotations
import os, sys, json, re, threading, hashlib, base64, shutil, traceback
from pathlib import Path
from dataclasses import dataclass
from PySide6.QtCore import Qt, QThread, Signal, QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QTabWidget,QTextEdit,QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QFormLayout,QFileDialog,QMessageBox,
    QListWidget,QListWidgetItem,QSplitter,QGroupBox,QStatusBar,QInputDialog,QTableWidget,QTableWidgetItem)

APP_NAME='DocChat CNL Pro'
if getattr(sys,'frozen',False):
    ROOT=Path(sys.executable).resolve().parent
    BUNDLE=Path(getattr(sys,'_MEIPASS',ROOT))
else:
    ROOT=Path(__file__).resolve().parents[1]
    BUNDLE=ROOT
DATA=Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'DocChatCNLPro'
DATA.mkdir(parents=True,exist_ok=True)
MODEL_NAME='qwen2.5-1.5b-instruct-q4_k_m.gguf'
MODEL_CANDIDATES=[BUNDLE/'app'/'models'/MODEL_NAME, ROOT/'_internal'/'app'/'models'/MODEL_NAME, ROOT/'app'/'models'/MODEL_NAME, DATA/'models'/MODEL_NAME]
MODEL_PATH=next((p for p in MODEL_CANDIDATES if p.is_file()), MODEL_CANDIDATES[0])
DB_DEFAULT=BUNDLE/'database'/'Medicina_V5.15_Pach-5.md'
GUARD=('Ești DocChat CNL Pro, asistent local de documentare medicală. Răspunde în română. '
       'Folosește cu prioritate fragmentele furnizate și precizează când informația nu apare în documente. '
       'Nu inventa surse, valori sau citate. Nu formula diagnostice definitive și nu prescrie tratamente ori doze. '
       'Semnalează urgențele și recomandă evaluarea de către personal medical; pentru urgențe imediate, 112. '
       'Răspunsurile sunt suport documentar și nu înlocuiesc judecata clinicianului.')

class ModelWorker(QThread):
    ready=Signal(bool,str)
    def run(self):
        try:
            # PyInstaller/Windows: înregistrează explicit directoarele DLL înaintea importului nativ.
            dll_handles=[]
            if getattr(sys,'frozen',False) and hasattr(os,'add_dll_directory'):
                for d in [BUNDLE/'llama_cpp'/'lib', BUNDLE/'llama_cpp', BUNDLE]:
                    if d.is_dir():
                        try: dll_handles.append(os.add_dll_directory(str(d)))
                        except OSError: pass
            if not MODEL_PATH.is_file():
                locations='; '.join(str(x) for x in MODEL_CANDIDATES)
                raise FileNotFoundError(f'Modelul Qwen nu a fost găsit. Căi verificate: {locations}')
            from llama_cpp import Llama
            threads=max(1,min(4,(os.cpu_count() or 2)-1))
            self.llm=Llama(model_path=str(MODEL_PATH),n_ctx=4096,n_threads=threads,verbose=False)
            self.ready.emit(True,'Motor AI încărcat.')
        except Exception as e: self.ready.emit(False,str(e))

class ChatWorker(QThread):
    finished_text=Signal(str)
    def __init__(self,llm,messages,opts): super().__init__(); self.llm=llm; self.messages=messages; self.opts=opts
    def run(self):
        try:
            out=self.llm.create_chat_completion(messages=self.messages,temperature=self.opts['temperature'],top_p=self.opts['top_p'],max_tokens=self.opts['tokens'])
            self.finished_text.emit(out['choices'][0]['message'].get('content',''))
        except Exception as e: self.finished_text.emit('Eroare AI: '+str(e))

def split_chunks(text, size=1200):
    paras=[re.sub(r'\s+',' ',p).strip() for p in re.split(r'\n\s*\n',text) if p.strip()]
    out=[]; buf=''
    for p in paras:
        if len(buf)+len(p)>size and buf: out.append(buf); buf=''
        buf=(buf+' '+p).strip()
    if buf: out.append(buf)
    return out

def rank_chunks(query,chunks,k):
    terms=set(re.findall(r'\w+',query.lower()))
    scored=[]
    for c in chunks:
        words=re.findall(r'\w+',c.lower()); ws=set(words)
        score=sum((1+words.count(t))*1.0 for t in terms if t in ws)
        if score: scored.append((score,c))
    scored.sort(key=lambda x:x[0],reverse=True)
    return [c for _,c in scored[:k]]

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('DocChat CNL Pro'); self.resize(1180,780); self.setMinimumSize(900,620)
        self.settings=QSettings('CNL','DocChatCNLPro'); self.llm=None; self.model_worker=None; self.chat_worker=None
        self.chunks=[]; self.sources=[]; self.history=[]; self.patient_key=None; self.patient_data=[]
        self._load_library()
        self.tabs=QTabWidget(); self.setCentralWidget(self.tabs)
        self._build_home(); self._build_chat(); self._build_library(); self._build_patients(); self._build_settings()
        self.setStatusBar(QStatusBar()); self.statusBar().showMessage('Interfață nativă. Motorul AI se încarcă…')
        self._style(); self._load_model()

    def _style(self):
        self.setStyleSheet('QMainWindow,QWidget{background:#f4f6fa;color:#172033;font-size:10pt} QTabWidget::pane{border:1px solid #d6dce7;background:white} QTabBar::tab{padding:12px 20px;background:#e8edf5} QTabBar::tab:selected{background:#17365d;color:white} QPushButton{background:#174a7e;color:white;border:0;border-radius:5px;padding:9px 14px} QPushButton:hover{background:#23639d} QTextEdit,QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QListWidget,QTableWidget{background:white;border:1px solid #cbd4e1;border-radius:4px;padding:6px} QGroupBox{font-weight:bold;border:1px solid #cbd4e1;border-radius:6px;margin-top:12px;padding:12px} QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px}')

    def _page(self):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(18,18,18,18); l.setSpacing(12); return w,l
    def _build_home(self):
        w,l=self._page(); title=QLabel('DocChat CNL Pro'); title.setStyleSheet('font-size:26pt;font-weight:700;color:#17365d'); l.addWidget(title)
        l.addWidget(QLabel('Platformă locală de documentare medicală • funcționare offline • date păstrate pe dispozitiv'))
        self.home_ai=QLabel('Motor AI: se încarcă…'); self.home_db=QLabel(f'Bibliotecă activă: {len(self.chunks)} fragmente')
        l.addWidget(self.home_ai); l.addWidget(self.home_db)
        box=QGroupBox('Module'); bl=QHBoxLayout(box)
        for name,tab in [('Conversație AI',1),('Bibliotecă medicală',2),('Pacienți',3),('Setări',4)]:
            b=QPushButton(name); b.clicked.connect(lambda _,t=tab:self.tabs.setCurrentIndex(t)); bl.addWidget(b)
        l.addWidget(box); note=QLabel('Atenție: aplicația oferă suport documentar. Verificarea clinică de către personal calificat rămâne obligatorie.'); note.setWordWrap(True); l.addWidget(note); l.addStretch(); self.tabs.addTab(w,'Acasă')

    def _build_chat(self):
        w,l=self._page(); split=QSplitter(Qt.Vertical)
        self.chat_view=QTextEdit(); self.chat_view.setReadOnly(True); self.chat_view.setPlaceholderText('Conversația va apărea aici…'); split.addWidget(self.chat_view)
        bottom=QWidget(); bl=QVBoxLayout(bottom); row=QHBoxLayout(); self.question=QLineEdit(); self.question.setPlaceholderText('Scrie întrebarea…'); self.question.returnPressed.connect(self.ask); send=QPushButton('Trimite'); send.clicked.connect(self.ask); row.addWidget(self.question); row.addWidget(send); bl.addLayout(row)
        self.chat_hint=QLabel('Răspunsurile sunt generate local, pe dispozitiv.'); bl.addWidget(self.chat_hint); split.addWidget(bottom); split.setSizes([550,100]); l.addWidget(split); self.tabs.addTab(w,'DocChat AI')

    def _build_library(self):
        w,l=self._page(); row=QHBoxLayout(); self.lib_list=QListWidget(); self.lib_list.addItems(self.sources); row.addWidget(self.lib_list,2)
        side=QVBoxLayout(); side.addWidget(QLabel('Biblioteci medicale locale'))
        imp=QPushButton('Importă fișier .md / .txt'); imp.clicked.connect(self.import_library); side.addWidget(imp)
        rep=QPushButton('Înlocuiește biblioteca selectată'); rep.clicked.connect(self.replace_library); side.addWidget(rep)
        ren=QPushButton('Redenumește biblioteca selectată'); ren.clicked.connect(self.rename_library); side.addWidget(ren)
        dele=QPushButton('Șterge biblioteca selectată'); dele.clicked.connect(self.delete_library); side.addWidget(dele)
        rem=QPushButton('Reîncarcă / reindexează'); rem.clicked.connect(self._load_library); side.addWidget(rem); side.addStretch(); row.addLayout(side,1); l.addLayout(row)
        self.tabs.addTab(w,'Bibliotecă')

    def _build_patients(self):
        w,l=self._page(); l.addWidget(QLabel('Registru local de pacienți — separat de biblioteca medicală. Datele sunt criptate într-un seif local.'))
        row=QHBoxLayout(); self.patient_status=QLabel('Seiful nu este deblocat.'); unlock=QPushButton('Creează / deblochează seiful'); unlock.clicked.connect(self.unlock_vault); row.addWidget(self.patient_status); row.addWidget(unlock); l.addLayout(row)
        self.patient_table=QTableWidget(0,3); self.patient_table.setHorizontalHeaderLabels(['ID','Nume / cod','Observații']); self.patient_table.setSelectionBehavior(self.patient_table.SelectionBehavior.SelectRows); l.addWidget(self.patient_table)
        form=QFormLayout(); self.p_name=QLineEdit(); self.p_note=QTextEdit(); self.p_note.setMaximumHeight(90); form.addRow('Nume sau cod pacient',self.p_name); form.addRow('Notițe / antecedente',self.p_note); l.addLayout(form)
        rowbtn=QHBoxLayout(); save=QPushButton('Adaugă pacient'); save.clicked.connect(self.save_patient); rowbtn.addWidget(save)
        attach=QPushButton('Atașează analiză / document'); attach.clicked.connect(self.attach_patient_document); rowbtn.addWidget(attach)
        docs=QPushButton('Vezi documentele pacientului'); docs.clicked.connect(self.show_patient_documents); rowbtn.addWidget(docs)
        l.addLayout(rowbtn); l.addStretch(); self.tabs.addTab(w,'Pacienți')

    def _build_settings(self):
        w,l=self._page(); form=QFormLayout()
        self.tokens=QComboBox(); self.tokens.addItems(['512','1024','2048','4096','8192','16000']); self._restore_combo(self.tokens,'tokens','1024')
        self.topk=QComboBox(); self.topk.addItems(['5','10','15','20','25','30','35']); self._restore_combo(self.topk,'topk','10')
        self.ctx=QComboBox(); self.ctx.addItems(['2048','4096','8192','16384','32768']); self._restore_combo(self.ctx,'ctx','4096')
        self.temp=QDoubleSpinBox(); self.temp.setRange(0,2); self.temp.setSingleStep(.05); self.temp.setValue(float(self.settings.value('temperature',.15)))
        self.topp=QDoubleSpinBox(); self.topp.setRange(.05,1); self.topp.setSingleStep(.05); self.topp.setValue(float(self.settings.value('top_p',.9)))
        self.threads=QSpinBox(); self.threads.setRange(1,64); self.threads.setValue(int(self.settings.value('threads',max(2,(os.cpu_count() or 4)-1))))
        form.addRow('Tokeni răspuns (limita modelului)',self.tokens); form.addRow('Fragmente căutate',self.topk); form.addRow('Context solicitat',self.ctx); form.addRow('Temperature',self.temp); form.addRow('Top-P',self.topp); form.addRow('Fire CPU',self.threads); l.addLayout(form)
        save=QPushButton('Salvează setările'); save.clicked.connect(self.save_settings); l.addWidget(save)
        l.addWidget(QLabel('Notă: modelul Qwen 1.5B actual este configurat cu context 4096. Opțiunile superioare sunt pregătite pentru modele viitoare și nu măresc capacitatea modelului instalat.'))
        l.addStretch(); self.tabs.addTab(w,'Setări AI')
    def _restore_combo(self,c,key,default): c.setCurrentText(str(self.settings.value(key,default)))
    def save_settings(self):
        for k,v in [('tokens',self.tokens.currentText()),('topk',self.topk.currentText()),('ctx',self.ctx.currentText()),('temperature',self.temp.value()),('top_p',self.topp.value()),('threads',self.threads.value())]: self.settings.setValue(k,v)
        QMessageBox.information(self,'Setări','Setările au fost salvate local. Unele modificări de motor necesită repornirea aplicației.')
    def _load_model(self):
        self.model_worker=ModelWorker(); self.model_worker.ready.connect(self._model_ready); self.model_worker.start()
    def _model_ready(self,ok,msg):
        if ok: self.llm=self.model_worker.llm; self.home_ai.setText('Motor AI: încărcat și pregătit'); self.statusBar().showMessage(msg)
        else: self.home_ai.setText('Motor AI: indisponibil — '+msg); self.statusBar().showMessage('Eroare la încărcarea motorului AI')
    def _load_library(self):
        self.chunks=[]; self.sources=[]
        files=[DB_DEFAULT] if DB_DEFAULT.exists() else []
        extra=DATA/'libraries'; extra.mkdir(exist_ok=True); files += list(extra.glob('*.md'))+list(extra.glob('*.txt'))
        for f in files:
            try:
                txt=f.read_text(encoding='utf-8',errors='replace'); self.chunks.extend(split_chunks(txt)); self.sources.append(f.name)
            except Exception: pass
        if hasattr(self,'lib_list'): self.lib_list.clear(); self.lib_list.addItems(self.sources)
        if hasattr(self,'home_db'): self.home_db.setText(f'Biblioteci active: {len(self.sources)} • {len(self.chunks)} fragmente')
    def import_library(self):
        f,_=QFileDialog.getOpenFileName(self,'Importă bibliotecă medicală','','Documente (*.md *.txt)')
        if not f:return
        p=Path(f); dest=DATA/'libraries'/p.name
        if dest.exists():
            QMessageBox.warning(self,'Import','Există deja un fișier cu acest nume. Redenumește documentul înainte de import.'); return
        shutil.copy2(p,dest); self._load_library(); QMessageBox.information(self,'Import','Biblioteca a fost importată și indexată local.')
    def _selected_library(self):
        item=self.lib_list.currentItem() if hasattr(self,'lib_list') else None
        if not item: return None
        name=item.text()
        candidate=DATA/'libraries'/name
        if candidate.exists(): return candidate
        if DB_DEFAULT.name==name and DB_DEFAULT.exists(): return DB_DEFAULT
        return None
    def replace_library(self):
        old=self._selected_library()
        if not old:
            QMessageBox.information(self,'Bibliotecă','Selectează mai întâi o bibliotecă importată. Baza inclusă în aplicație nu se suprascrie.'); return
        src,_=QFileDialog.getOpenFileName(self,'Alege noua versiune','','Documente (*.md *.txt)')
        if not src:return
        try:
            tmp=old.with_suffix(old.suffix+'.tmp'); shutil.copy2(src,tmp); tmp.replace(old); self._load_library()
            QMessageBox.information(self,'Bibliotecă','Biblioteca a fost înlocuită și reindexată.')
        except Exception as e: QMessageBox.critical(self,'Bibliotecă',str(e))
    def rename_library(self):
        old=self._selected_library()
        if not old or old.parent != DATA/'libraries':
            QMessageBox.information(self,'Bibliotecă','Poți redenumi numai bibliotecile importate.'); return
        name,ok=QInputDialog.getText(self,'Redenumește','Noul nume (fără extensie):',text=old.stem)
        if ok and name.strip():
            dest=old.with_name(re.sub(r'[^\w.-]','_',name.strip())+old.suffix)
            if dest.exists(): QMessageBox.warning(self,'Bibliotecă','Există deja un fișier cu acest nume.'); return
            old.rename(dest); self._load_library()
    def delete_library(self):
        old=self._selected_library()
        if not old or old.parent != DATA/'libraries':
            QMessageBox.information(self,'Bibliotecă','Baza inclusă în aplicație nu poate fi ștearsă.'); return
        if QMessageBox.question(self,'Confirmare',f'Ștergi biblioteca {old.name}?')==QMessageBox.StandardButton.Yes:
            old.unlink(missing_ok=True); self._load_library()
    def ask(self):
        q=self.question.text().strip()
        if not q:return
        if not self.llm: QMessageBox.warning(self,'Motor AI','Motorul AI nu este încă disponibil. Verifică mesajul de stare.'); return
        self.question.clear(); self.chat_view.append(f'<b>Tu:</b> {q}'); self.chat_hint.setText('AI generează răspunsul…')
        selected=rank_chunks(q,self.chunks,int(self.topk.currentText()))
        context='\n\n--- FRAGMENT ---\n'.join(selected) if selected else 'Nu au fost găsite fragmente relevante în bibliotecile încărcate.'
        prompt='Fragmente din bibliotecile medicale locale:\n'+context+'\n\nÎntrebare: '+q+'\nRăspunde indicând limitele informației disponibile.'
        maxctx=min(int(self.ctx.currentText()),4096); maxtok=min(int(self.tokens.currentText()),max(128,maxctx-512))
        messages=[{'role':'system','content':GUARD},{'role':'user','content':prompt}]
        self.chat_worker=ChatWorker(self.llm,messages,{'temperature':self.temp.value(),'top_p':self.topp.value(),'tokens':maxtok}); self.chat_worker.finished_text.connect(self._answer); self.chat_worker.start()
    def _answer(self,text): self.chat_view.append(f'<b>DocChat AI:</b> {text}<br>'); self.chat_hint.setText('Gata.')
    def unlock_vault(self):
        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.backends import default_backend
        except Exception as e: QMessageBox.critical(self,'Criptare',str(e)); return
        path=DATA/'patients.vault'; saltpath=DATA/'patients.salt'
        pw,ok=QInputDialog.getText(self,'Seif pacienți','Parolă pentru criptarea datelor:',QLineEdit.Password)
        if not ok or not pw:return
        if not saltpath.exists(): salt=os.urandom(16); saltpath.write_bytes(salt)
        else: salt=saltpath.read_bytes()
        kdf=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=600000,backend=default_backend())
        key=base64.urlsafe_b64encode(kdf.derive(pw.encode()))
        self.patient_fernet=Fernet(key)
        if path.exists():
            try:self.patient_data=json.loads(self.patient_fernet.decrypt(path.read_bytes()).decode())
            except Exception: QMessageBox.critical(self,'Seif','Parolă incorectă sau seif deteriorat.'); self.patient_fernet=None; return
        else:self.patient_data=[]
        self.patient_key=True; self.patient_status.setText('Seif deblocat — date criptate local.'); self._refresh_patients()
    def _refresh_patients(self):
        self.patient_table.setRowCount(len(self.patient_data))
        for i,p in enumerate(self.patient_data):
            for j,k in enumerate(['id','name','note']): self.patient_table.setItem(i,j,QTableWidgetItem(str(p.get(k,''))))
    def save_patient(self):
        if not getattr(self,'patient_key',False): QMessageBox.warning(self,'Seif','Deblochează mai întâi seiful.'); return
        name=self.p_name.text().strip()
        if not name: QMessageBox.warning(self,'Pacient','Introdu un nume sau cod.'); return
        self.patient_data.append({'id':max([int(x.get('id',0)) for x in self.patient_data] or [0])+1,'name':name,'note':self.p_note.toPlainText(),'documents':[]})
        enc=self.patient_fernet.encrypt(json.dumps(self.patient_data,ensure_ascii=False).encode())
        self._persist_patients(); self._refresh_patients(); self.p_name.clear(); self.p_note.clear()
    def _persist_patients(self):
        enc=self.patient_fernet.encrypt(json.dumps(self.patient_data,ensure_ascii=False).encode())
        tmp=DATA/'patients.vault.tmp'; tmp.write_bytes(enc); tmp.replace(DATA/'patients.vault')
    def _selected_patient(self):
        row=self.patient_table.currentRow()
        if row<0 or row>=len(self.patient_data):
            QMessageBox.information(self,'Pacient','Selectează mai întâi un pacient din tabel.'); return None
        return self.patient_data[row]
    def attach_patient_document(self):
        if not getattr(self,'patient_key',False): QMessageBox.warning(self,'Seif','Deblochează mai întâi seiful.'); return
        patient=self._selected_patient()
        if not patient:return
        path,_=QFileDialog.getOpenFileName(self,'Atașează document medical','','Documente (*.pdf *.jpg *.jpeg *.png *.txt *.md);;Toate fișierele (*.*)')
        if not path:return
        try:
            raw=Path(path).read_bytes()
            if len(raw)>20*1024*1024: raise ValueError('Fișierul depășește limita de 20 MB.')
            patient.setdefault('documents',[]).append({'name':Path(path).name,'data':base64.b64encode(raw).decode('ascii'),'size':len(raw)})
            self._persist_patients(); QMessageBox.information(self,'Document','Documentul a fost atașat și inclus în seiful criptat.')
        except Exception as e: QMessageBox.critical(self,'Document',str(e))
    def show_patient_documents(self):
        if not getattr(self,'patient_key',False): QMessageBox.warning(self,'Seif','Deblochează mai întâi seiful.'); return
        patient=self._selected_patient()
        if not patient:return
        docs=patient.get('documents',[])
        if not docs: QMessageBox.information(self,'Documente','Pacientul nu are documente atașate.'); return
        names='\n'.join(f"{i+1}. {d.get('name','document')} ({d.get('size',0)} bytes)" for i,d in enumerate(docs))
        choice,ok=QInputDialog.getItem(self,'Documente pacient','Selectează documentul pentru export:',[d.get('name','document') for d in docs],0,False)
        if not ok:return
        d=docs[[x.get('name') for x in docs].index(choice)]
        dest,_=QFileDialog.getSaveFileName(self,'Salvează o copie',choice,'Toate fișierele (*.*)')
        if dest:
            try: Path(dest).write_bytes(base64.b64decode(d['data']))
            except Exception as e: QMessageBox.critical(self,'Export',str(e))

if __name__=='__main__':
    app=QApplication(sys.argv); app.setOrganizationName('CNL'); app.setApplicationName('DocChatCNLPro'); win=MainWindow(); win.show(); sys.exit(app.exec())
