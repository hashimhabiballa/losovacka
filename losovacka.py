import sys
import os
import json
import random
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox, QSizePolicy, QCheckBox, QGridLayout,
    QScrollArea
)
from PyQt6.QtGui import QFont
from PyQt6.QtCore import Qt, QTimer
def resource_path(relative_path):
    """
    Vrací cestu k souboru podle následující logiky:
    1) Pokud existuje složka 'data' vedle spuštěného exe, použije externí data.
    2) Jinak použije přibalená data v PyInstalleru (sys._MEIPASS).
    3) V režimu vývoje použije adresář skriptu.
    """
    if getattr(sys, 'frozen', False):
        # Adresář, kde je spuštěný exe
        exe_dir = os.path.dirname(sys.executable)
        external_data_dir = os.path.join(exe_dir, 'data')
        if os.path.isdir(external_data_dir):
            # Použij externí data vedle exe
            base_path = exe_dir
        else:
            # Použij přibalená data v PyInstalleru
            base_path = getattr(sys, '_MEIPASS', exe_dir)
    else:
        # Vývojové prostředí - adresář skriptu
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, relative_path)

def load_programy(data_dir="data"):
    programy = {}
    for fname in os.listdir(resource_path(data_dir)):
        if fname.endswith(".json"):
            print(resource_path(os.path.join(data_dir, fname)))
            with open(resource_path(os.path.join(data_dir, fname)), "r", encoding="utf-8") as f:
                data = json.load(f)
                programy[f"{data['program']} ({data['zkratka']})"] = data
    return programy

class QuestionDrawApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Losování státnicových otázek")
        self.setGeometry(0, 0, 1200, 750)
        self.setFont(QFont("Arial", 12))
        self.programy = load_programy()
        self.selected_program = None

        # Slouží k udržení přehledu o již vylosovaných otázkách
        # (klíč = kód okruhu, hodnota = množina indexů)
        self.used_questions = {}

        # Aktuální log file name (nastaví se po prvním losu nebo stop_rolling)
        self.current_log_filename = ""

        # Proměnné pro rolling režim (globální):
        self.timer = None
        # Seznam čtyřek pro globální rolling: (kod, cislo_label, text_label, přelosovat_button)
        self.rolling_widgets = []
        self.current_okruhy = []

        # Proměnné pro rolling jednoho okruhu:
        # {kod: (timer, cislo_label, text_label, button)}
        self.single_rolling = {}

        # -------------- VYTVOŘENÍ LAYOUTU OKNA --------------
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Horní sekce (fixní): výběr programu, checkboxy, tlačítko
        controls_widget = QWidget()
        controls_layout = QVBoxLayout(controls_widget)
        controls_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 1) Výběr programu
        #lbl = QLabel("Vyberte specializaci:")
        #lbl.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        #controls_layout.addWidget(lbl)

        # Původní QVBoxLayout nahradíme QGridLayout
        self.program_buttons_layout = QGridLayout()
        self.program_buttons_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.program_buttons = {}

        # Přidáme tlačítka do gridu se 2 sloupci
        for i, prog_name in enumerate(self.programy.keys()):
            btn = QPushButton(prog_name)
            btn.setFont(QFont("Arial", 14, QFont.Weight.Bold))
            btn.setStyleSheet("padding: 6px; margin-bottom: 6px;")
            btn.clicked.connect(lambda _, p=prog_name: self.select_program(p))
            row = i // 2  # index řádku
            col = i % 2  # index sloupce (0 nebo 1)
            self.program_buttons_layout.addWidget(btn, row, col)
            self.program_buttons[prog_name] = btn

        controls_layout.addLayout(self.program_buttons_layout)



        # Horizontální layout pro checkboxy
        checkbox_layout = QHBoxLayout()

        # 2) Checkbox „Neopakovať otázky pri losovaní“
        self.no_repeat_checkbox = QCheckBox("Neopakovať otázky pri losovaní")
        self.no_repeat_checkbox.setFont(QFont("Arial", 12))
        checkbox_layout.addWidget(self.no_repeat_checkbox)

        self.log_checkbox = QCheckBox("Uložit vylosované otázky do souboru")
        self.log_checkbox.setFont(QFont("Arial", 12))
        checkbox_layout.addWidget(self.log_checkbox)

        # 3) Checkbox „Manuálne zastaviť losovanie“
        self.manual_stop_checkbox = QCheckBox("Manuálne zastaviť losovanie")
        self.manual_stop_checkbox.setFont(QFont("Arial", 12))
        checkbox_layout.addWidget(self.manual_stop_checkbox)

        # Přidání layoutu checkboxů do hlavního layoutu
        checkbox_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        main_layout.addLayout(checkbox_layout)

        # 4) Tlačítko pro losování / vypnutí rollingu
        self.draw_button = QPushButton("🎲  Vylosovat otázky  🎲")
        self.draw_button.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.draw_button.setStyleSheet("""
            QPushButton {
                background-color: #ffb703;
                color: #222;
                border: 3px solid #fb8500;
                border-radius: 10px;
                padding: 10px 0px;
                margin-top: 10px;
                box-shadow: 0px 4px 16px #88888844;
            }
            QPushButton:hover {
                background-color: #fb8500;
                color: #fff;
            }
        """)
        self.draw_button.clicked.connect(self.draw_questions)
        self.draw_button.setEnabled(False)
        controls_layout.addWidget(self.draw_button)

        # Přidáme horní sekci do hlavního layoutu
        main_layout.addWidget(controls_widget)

        # Spodní sekce: scrollovatelná oblast s výsledky
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        # Vnitřní widget, do kterého budeme přidávat otázky
        self.questions_widget = QWidget()
        self.questions_layout = QVBoxLayout(self.questions_widget)
        self.questions_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.questions_widget)
        # Vložíme scrollovatelnou oblast do hlavního layoutu
        main_layout.addWidget(self.scroll)

        # Pro zpětnou kompatibilitu: alias pro vkládání výsledků
        self.result_area = self.questions_layout

        # Slouží k uchování finálních vyšlých otázek (kód okruhu -> index)
        self.drawn_questions = {}

    def select_program(self, program_nazev):
        # Zvýraznění vybraného tlačítka
        for name, btn in self.program_buttons.items():
            if name == program_nazev:
                btn.setStyleSheet(
                    "padding: 6px; margin-bottom: 6px; background-color: #e0e7ff; border: 2px solid #003399;"
                )
            else:
                btn.setStyleSheet("padding: 6px; margin-bottom: 6px;")
        self.selected_program = program_nazev
        self.draw_button.setEnabled(True)
        self.clear_results()
        # Po změně programu vyprázdníme historii použitých otázek
        self.used_questions = {}
        # Resetujeme jméno logu
        self.current_log_filename = ""
        # Zrušíme případné probíhající single rollingy
        for kod, (timer, _, _, button) in self.single_rolling.items():
            if timer.isActive():
                timer.stop()
            button.setText("Přelosovat")
            try:
                button.clicked.disconnect()
            except:
                pass
            button.clicked.connect(
                lambda _, k=kod, l=button.property("text_label"), c=button.property("cislo_label"):
                self.redraw_question(k, l, c, button)
            )
        self.single_rolling.clear()

    def clear_results(self):
        # Odstraní všechny widgety ze sekce výsledků
        for i in reversed(range(self.result_area.count())):
            item = self.result_area.itemAt(i)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
                item.layout().deleteLater()

    def draw_questions(self):
        # Vstupní bod pro stisk tlačítka: rozhodneme, jestli jde o okamžité losování
        # nebo o spuštění rollingu (pokud je checked „Manuálně zastaviť losovanie“).
        if not self.selected_program:
            QMessageBox.warning(self, "Chyba", "Nejprve vyberte studijní program.")
            return

        # Pokud už globální rolling běží, ignorujeme další stisky draw_button
        if self.timer and self.timer.isActive():
            return

        if self.manual_stop_checkbox.isChecked():
            self.start_rolling()
        else:
            self.instant_draw()

    def instant_draw(self):
        # Okamžité jednorázové vylosování (bez globálního rollingu)
        self.clear_results()
        okruhy = self.programy[self.selected_program]["okruhy"]

        # Pokud není checked „Neopakovať“, smažeme historii, aby se otázky mohly opakovat
        if not self.no_repeat_checkbox.isChecked():
            self.used_questions = {}

        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{time_str}.txt"

        # Uložíme do atributu, aby redraw_question vědělo, kam má zapisovat
        self.current_log_filename = filename

        log_lines = []
        log_lines.append(f"Losovanie dňa {now.strftime('%Y-%m-%d %H:%M:%S')}\n")
        log_lines.append("=" * 50 + "\n")

        self.drawn_questions = {}

        for okruh in okruhy:
            kod = okruh["kod"]
            otazky = okruh["otazky"]
            if not otazky:
                continue

            used_set = self.used_questions.get(kod, set())
            idx = None

            if self.no_repeat_checkbox.isChecked():
                all_indices = set(range(len(otazky)))
                available = all_indices - used_set
                if not available:
                    QMessageBox.information(
                        self,
                        "Vyčerpané otázky",
                        f"V okruhu {kod} sú vyčerpané všetky otázky."
                    )
                    continue
                idx = random.choice(list(available))
                used_set.add(idx)
                self.used_questions[kod] = used_set
            else:
                idx = random.randrange(len(otazky))

            self.drawn_questions[kod] = idx
            cislo = idx + 1

            log_lines.append(f"{kod} – {okruh['nazev']}: otázka {cislo}: {otazky[idx]}\n")

            # --- VYTVOŘENÍ GUI PRO JEDEN OKRUH ---
            row = QHBoxLayout()

            cislo_label = QLabel(str(cislo))
            cislo_label.setFont(QFont("Arial", 32, QFont.Weight.Bold))
            cislo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cislo_label.setFixedSize(100, 100)
            cislo_label.setStyleSheet("""
                background-color: #e0e7ff;
                border: 3px solid #003399;
                border-radius: 18px;
                color: #003399;
            """)

            text_label = QLabel(f"<b>{kod} – {okruh['nazev']}</b>: {otazky[idx]}")
            text_label.setFont(QFont("Arial", 13))
            text_label.setWordWrap(True)
            text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

            row.addWidget(cislo_label)
            row.addWidget(text_label)

            btn = QPushButton("Přelosovat")
            btn.setFont(QFont("Arial", 13, QFont.Weight.Bold))
            btn.setStyleSheet("padding: 10px;")
            # Abychom k pozdějšímu re‐připojení věděli, kde jsou labely, uložíme je do vlastností buttonu:
            btn.setProperty("text_label", text_label)
            btn.setProperty("cislo_label", cislo_label)
            btn.clicked.connect(
                lambda _, k=kod, l=text_label, c=cislo_label, b=btn:
                self.redraw_question(k, l, c, b)
            )
            row.addWidget(btn)

            # Vložíme řádek do oblasti výsledků
            self.result_area.addLayout(row)
            # --- KONEC GUI PRO JEDEN OKRUH ---

        # Zápis do logu
        if self.log_checkbox.isChecked():
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.writelines(log_lines)
            except Exception as e:
                QMessageBox.warning(self, "Chyba", f"Nepodařilo se uložit log: {e}")

    def start_rolling(self):
        # Spuštění globálního rollingu: připravíme grafické prvky a startujeme timer
        self.clear_results()
        okruhy = self.programy[self.selected_program]["okruhy"]
        # Filtrujeme jen okruhy, které mají alespoň 1 otázku
        self.current_okruhy = [ok for ok in okruhy if ok["otazky"]]

        # Pokud není checked „Neopakovať“, čistíme historii
        if not self.no_repeat_checkbox.isChecked():
            self.used_questions = {}

        # Pro každý okruh vytvoříme řádek s cislo_label, text_label a tlačítkem „Přelosovat“
        # Během globálního rollingu tlačítko nejprve deaktivujeme, po stopu ho povolíme.
        self.rolling_widgets = []
        for okruh in self.current_okruhy:
            kod = okruh["kod"]
            otazky = okruh["otazky"]

            row = QHBoxLayout()

            cislo_label = QLabel("–")
            cislo_label.setFont(QFont("Arial", 32, QFont.Weight.Bold))
            cislo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cislo_label.setFixedSize(100, 100)
            cislo_label.setStyleSheet("""
                background-color: #e0e7ff;
                border: 3px solid #003399;
                border-radius: 18px;
                color: #003399;
            """)

            text_label = QLabel(f"<b>{kod} – {okruh['nazev']}</b>: –")
            text_label.setFont(QFont("Arial", 13))
            text_label.setWordWrap(True)
            text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

            row.addWidget(cislo_label)
            row.addWidget(text_label)

            btn = QPushButton("Přelosovat")
            btn.setFont(QFont("Arial", 13, QFont.Weight.Bold))
            btn.setStyleSheet("padding: 10px;")
            btn.setEnabled(False)  # Deaktivujeme během globálního rollingu
            row.addWidget(btn)

            self.result_area.addLayout(row)
            # Uložíme si všechny prvky, abychom je mohli později updateovat a po stopu aktivovat
            self.rolling_widgets.append((kod, cislo_label, text_label, btn))

        # Přepneme tlačítko pro zastavení globálního rollingu
        self.draw_button.setText("Losování stop")
        try:
            self.draw_button.clicked.disconnect()
        except:
            pass
        self.draw_button.clicked.connect(self.stop_rolling)

        # Zakážeme změnu programu a oba globální checkboxy
        for btn in self.program_buttons.values():
            btn.setEnabled(False)
        self.no_repeat_checkbox.setEnabled(False)
        self.manual_stop_checkbox.setEnabled(False)

        # Spustíme timer, který každých 100 ms zavolá update_rolling()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_rolling)
        self.timer.start(100)

    def update_rolling(self):
        # Během globálního rollingu náhodně měníme zobrazené otázky pro každý okruh
        for kod, cislo_label, text_label, btn in self.rolling_widgets:
            okruh = next(o for o in self.current_okruhy if o["kod"] == kod)
            otazky = okruh["otazky"]
            used_set = self.used_questions.get(kod, set())

            if self.no_repeat_checkbox.isChecked():
                all_indices = set(range(len(otazky)))
                available = all_indices - used_set
                if not available:
                    cislo_label.setText("–")
                    text_label.setText(f"<b>{kod} – {okruh['nazev']}</b>: –")
                    continue
                idx = random.choice(list(available))
            else:
                idx = random.randrange(len(otazky))

            cislo = idx + 1
            cislo_label.setText(str(cislo))
            text_label.setText(f"<b>{kod} – {okruh['nazev']}</b>: {otazky[idx]}")
            # Dočasně uchováme poslední idx
            self.drawn_questions[kod] = idx

    def stop_rolling(self):
        # Zastavíme globální timer, pokud běží
        if self.timer and self.timer.isActive():
            self.timer.stop()

        # Pokud je zaškrtnuté „Neopakovať otázky pri losovaní“, přidáme
        # právě vybrané indexy do used_questions
        if self.no_repeat_checkbox.isChecked():
            for kod, idx in self.drawn_questions.items():
                used_set = self.used_questions.get(kod, set())
                used_set.add(idx)
                self.used_questions[kod] = used_set

        # Vytvoříme nový logovací soubor
        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{time_str}.txt"
        # Uložíme si jméno souboru, aby redraw_question vědělo, kam zapisovat
        self.current_log_filename = filename

        log_lines = []
        log_lines.append(f"Losovanie (manual stop) dňa {now.strftime('%Y-%m-%d %H:%M:%S')}\n")
        log_lines.append("=" * 50 + "\n")

        # Projdeme všechny položky v drawn_questions a zkusíme najít odpovídající okruh
        for kod, idx in self.drawn_questions.items():
            okruh = None
            for o in self.current_okruhy:
                if o["kod"] == kod:
                    okruh = o
                    break
            # Pokud pro daný kod už není okruh v current_okruhy, přeskočíme ho
            if okruh is None:
                continue

            otazky = okruh["otazky"]
            cislo = idx + 1
            log_lines.append(f"{kod} – {okruh['nazev']}: otázka {cislo}: {otazky[idx]}\n")

        # Zápis logu do souboru
        if self.log_checkbox.isChecked():
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.writelines(log_lines)
            except Exception as e:
                QMessageBox.warning(self, "Chyba", f"Nepodařilo se uložit log: {e}")

        # Po zastavení globálního rollingu znovu povolíme tlačítka „Přelosovat“
        for kod, cislo_label, text_label, btn in self.rolling_widgets:
            btn.setEnabled(True)
            # Uložíme zpět vlastnosti, aby redraw_question našlo správné labely
            btn.setProperty("text_label", text_label)
            btn.setProperty("cislo_label", cislo_label)
            btn.clicked.connect(
                lambda _, k=kod, l=text_label, c=cislo_label, b=btn:
                self.redraw_question(k, l, c, b)
            )

        # Vrátíme hlavní tlačítko do původního stavu
        self.draw_button.setText("🎲  Vylosovat otázky  🎲")
        try:
            self.draw_button.clicked.disconnect()
        except:
            pass
        self.draw_button.clicked.connect(self.draw_questions)

        # Znovu povolíme výběr programu a oba globální checkboxy
        for btn in self.program_buttons.values():
            btn.setEnabled(True)
        self.no_repeat_checkbox.setEnabled(True)
        self.manual_stop_checkbox.setEnabled(True)

    def redraw_question(self, kod, label_widget, cislo_widget, button):
        """
        Přelosování jedné otázky v rámci zadaného okruhu (kod).
        Pokud je checked „Manuálně zastaviť losovanie“, spustí se single rolling.
        Jinak se otázka ihned přeloso­vá a případně se zapíše do logu.
        """
        # Pokud už běží single rolling pro tento kod, ignorujeme další požadavky
        if kod in self.single_rolling and self.single_rolling[kod][0].isActive():
            return

        # Pokud je manuální stop zaškrtnutý, spustíme single rolling pro tento okruh
        if self.manual_stop_checkbox.isChecked():
            self.start_single_rolling(kod, label_widget, cislo_widget, button)
            return

        # --- Jinak klasické okamžité přeloosování ---
        okruhy = self.programy[self.selected_program]["okruhy"]
        okruh = next(o for o in okruhy if o["kod"] == kod)
        otazky = okruh["otazky"]
        prev_idx = self.drawn_questions.get(kod, None)

        if prev_idx is None:
            # Pokud nemáme předchozí losování, uděláme celý instant_draw
            self.instant_draw()
            return

        if len(otazky) < 2:
            QMessageBox.information(self, "Nelze přelosovat", "V tomto okruhu je jen jedna otázka.")
            return

        # Výběr nové otázky respektující „Neopakovať“
        if self.no_repeat_checkbox.isChecked():
            used_set = self.used_questions.get(kod, set())
            all_indices = set(range(len(otazky)))
            available = all_indices - used_set
            if not available:
                QMessageBox.information(
                    self,
                    "Vyčerpané otázky",
                    f"V okruhu {kod} sú vyčerpané všetky otázky."
                )
                return
            idx = random.choice(list(available))
            used_set.add(idx)
            self.used_questions[kod] = used_set
        else:
            idx = prev_idx
            while idx == prev_idx:
                idx = random.randrange(len(otazky))

        # Aktualizujeme aktuální zobrazenou otázku
        self.drawn_questions[kod] = idx
        cislo = idx + 1
        cislo_widget.setText(str(cislo))
        label_widget.setText(f"<b>{kod} – {okruh['nazev']}</b>: {otazky[idx]}")

        # --- Logování přeloosování ---
        if self.current_log_filename and self.log_checkbox.isChecked():
            try:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                line = f"{now} – {kod} – {okruh['nazev']}: otázka {cislo}: {otazky[idx]}\n"
                with open(self.current_log_filename, "a", encoding="utf-8") as f:
                    f.write(line)
            except Exception as e:
                QMessageBox.warning(self, "Chyba při logování",
                                    f"Nepodařilo se doplnit přelosování do logu: {e}")

    def start_single_rolling(self, kod, label_widget, cislo_widget, button):
        """
        Spustí rolling pro jediný okruh kod. Změní tlačítko na „Přelosovat stop“,
        vytvoří a uloží QTimer do self.single_rolling[kod], který volá update_single_rolling.
        """
        # Deaktivujeme globální „Přelosovat“ pro tento okruh (button) a změníme text
        button.setText("Přelosovat stop")
        try:
            button.clicked.disconnect()
        except:
            pass

        # Uložíme labely a button pro pozdější užití v update a stop
        timer = QTimer(self)
        timer.setInterval(100)
        timer.timeout.connect(
            lambda: self.update_single_rolling(kod, label_widget, cislo_widget)
        )
        self.single_rolling[kod] = (timer, label_widget, cislo_widget, button)

        # Spojíme kliknutí „stop“ s metodou stop_single_rolling
        button.clicked.connect(lambda: self.stop_single_rolling(kod))

        # Spustíme timer
        timer.start()

    def update_single_rolling(self, kod, label_widget, cislo_widget):
        """
        Každých 100ms vybere novou náhodnou otázku z okruhu kod a aktualizuje labely.
        Respektuje „Neopakovať“. Nepřidává do used_questions – to uděláme až ve stop.
        """
        okruhy = self.programy[self.selected_program]["okruhy"]
        okruh = next(o for o in okruhy if o["kod"] == kod)
        otazky = okruh["otazky"]
        used_set = self.used_questions.get(kod, set())

        if self.no_repeat_checkbox.isChecked():
            all_indices = set(range(len(otazky)))
            available = all_indices - used_set
            if not available:
                # Pokud došly otázky, ponecháme "–"
                label_widget.setText(f"<b>{kod} – {okruh['nazev']}</b>: –")
                cislo_widget.setText("–")
                return
            idx = random.choice(list(available))
        else:
            idx = random.randrange(len(otazky))

        cislo = idx + 1
        cislo_widget.setText(str(cislo))
        label_widget.setText(f"<b>{kod} – {okruh['nazev']}</b>: {otazky[idx]}")
        # Dočasně uložíme do drawn_questions, ale do used_questions přidáme až v stop
        self.drawn_questions[kod] = idx

    def stop_single_rolling(self, kod):
        """
        Zastaví rolling pro daný kod. Přidá idx do used_questions (pokud no_repeat),
        zapíše do logu, vrátí tlačítko a click handler na redraw_question.
        """
        timer, label_widget, cislo_widget, button = self.single_rolling.get(kod, (None, None, None, None))
        if timer and timer.isActive():
            timer.stop()

        # Aktuální idx z drawn_questions
        idx = self.drawn_questions.get(kod)
        if idx is None:
            return

        # Přidáme do used_questions, pokud je no_repeat
        if self.no_repeat_checkbox.isChecked():
            used_set = self.used_questions.get(kod, set())
            used_set.add(idx)
            self.used_questions[kod] = used_set

        # Logování tohoto stopu
        if self.current_log_filename:
            okruhy = self.programy[self.selected_program]["okruhy"]
            okruh = next(o for o in okruhy if o["kod"] == kod)
            otazky = okruh["otazky"]
            cislo = idx + 1
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            line = f"{now} – {kod} – {okruh['nazev']}: otázka {cislo}: {otazky[idx]}\n"
            if self.log_checkbox.isChecked():
                try:
                    with open(self.current_log_filename, "a", encoding="utf-8") as f:
                        f.write(line)
                except Exception as e:
                    QMessageBox.warning(self, "Chyba při logování",
                                        f"Nepodařilo se doplnit přelosování do logu: {e}")

        # Vrátíme tlačítko do původního stavu
        button.setText("Přelosovat")
        try:
            button.clicked.disconnect()
        except:
            pass
        # Znovu připojíme redraw_question
        button.clicked.connect(
            lambda _, k=kod, l=label_widget, c=cislo_widget, b=button:
            self.redraw_question(k, l, c, b)
        )

        # Odebereme z self.single_rolling
        del self.single_rolling[kod]

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = QuestionDrawApp()
    win.show()
    sys.exit(app.exec())
