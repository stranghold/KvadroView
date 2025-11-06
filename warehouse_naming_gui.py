"""GUI для выбора названия склада и настройки параметров обработки"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import json
import sys
import io

from encoding_utils import setup_utf8_encoding
setup_utf8_encoding()

from orthomosaic_viewer_gui import OrthomosaicViewerGUI


class WarehouseNamingGUI(tk.Tk):
    """GUI для выбора названия склада и запуска обработки"""
    
    def __init__(self):
        super().__init__()
        self.title('Thermal Warehouse Processor - Name Selection')
        self.geometry('600x500')
        self.resizable(False, False)
        
        self.flight_dir = None
        self.warehouse_name = tk.StringVar(value="Warehouse")
        self.region_polygons = []  # Сохраненные полигоны выделенных областей
        
        self._create_widgets()
        
    def _create_widgets(self):
        """Создает интерфейс GUI"""
        frm = ttk.Frame(self, padding=20)
        frm.pack(fill='both', expand=True)
        
        # Заголовок
        title_label = ttk.Label(frm, text='Thermal Warehouse Processor', 
                               font=('Arial', 16, 'bold'))
        title_label.pack(pady=10)
        
        # Выбор папки полета
        folder_label_frame = ttk.Frame(frm)
        folder_label_frame.pack(fill='x', pady=10)
        
        ttk.Label(folder_label_frame, text='Flight folder:', font=('Arial', 10)).pack(side='left')
        
        folder_frame = ttk.Frame(frm)
        folder_frame.pack(fill='x', pady=5)
        
        self.folder_var = tk.StringVar()
        self.folder_entry = ttk.Entry(folder_frame, textvariable=self.folder_var, width=60)
        self.folder_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))
        
        ttk.Button(folder_frame, text='Browse...', command=self.pick_folder).pack(side='right')
        
        # Название склада
        name_label_frame = ttk.Frame(frm)
        name_label_frame.pack(fill='x', pady=10)
        
        ttk.Label(name_label_frame, text='Warehouse name:', font=('Arial', 10)).pack(side='left')
        
        name_frame = ttk.Frame(frm)
        name_frame.pack(fill='x', pady=5)
        
        self.name_entry = ttk.Entry(name_frame, textvariable=self.warehouse_name, width=60)
        self.name_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))
        
        ttk.Button(name_frame, text='Suggest', command=self.suggest_name).pack(side='right')
        
        # Информация
        info_text = (
            "Enter a name for your warehouse.\n"
            "This name will be used for folder organization and report naming."
        )
        info_label = ttk.Label(frm, text=info_text, justify='left', 
                               font=('Arial', 9), foreground='gray')
        info_label.pack(pady=10, anchor='w')
        
        # Разделитель
        ttk.Separator(frm, orient='horizontal').pack(fill='x', pady=20)
        
        # Кнопки действий
        btn_frame = ttk.Frame(frm)
        btn_frame.pack(pady=20)
        
        self.open_map_btn = ttk.Button(
            btn_frame, 
            text='Open Orthomosaic Map',
            command=self.open_orthomosaic_map,
            state='disabled',
            width=25
        )
        self.open_map_btn.pack(side='left', padx=5)
        
        self.process_btn = ttk.Button(
            btn_frame,
            text='Process Selected Regions',
            command=self.process_regions,
            state='disabled',
            width=25
        )
        self.process_btn.pack(side='left', padx=5)
        
        # Лог
        log_label = ttk.Label(frm, text='Log:', font=('Arial', 10))
        log_label.pack(anchor='w', pady=(10, 5))
        
        log_frame = ttk.Frame(frm)
        log_frame.pack(fill='both', expand=True)
        
        self.log = tk.Text(log_frame, height=8, wrap='word', font=('Consolas', 9))
        self.log.pack(side='left', fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(log_frame, orient='vertical', command=self.log.yview)
        scrollbar.pack(side='right', fill='y')
        self.log.config(yscrollcommand=scrollbar.set)
    
    def pick_folder(self):
        """Выбор папки полета"""
        d = filedialog.askdirectory(title='Select flight folder')
        if d:
            self.flight_dir = Path(d)
            self.folder_var.set(str(self.flight_dir))
            
            # Создаем структуру папок автоматически
            self._create_folder_structure()
            
            # Предлагаем название на основе папки
            self.suggest_name()
            
            # Включаем кнопки
            self.open_map_btn.config(state='normal')
            self.process_btn.config(state='normal')
            
            self._log(f"Selected folder: {self.flight_dir.name}")
            self._log("Folder structure created automatically")
    
    def _create_folder_structure(self):
        """Создает структуру папок для обработки"""
        if not self.flight_dir:
            return
        
        # Создаем папки для результатов
        folders = [
            self.flight_dir / 'processed' / '1.1',  # Аннотированные фото
            self.flight_dir / 'processed' / '1.2',  # TXT отчеты
            self.flight_dir / 'processed' / 'orthomosaic',  # Ортофотоплан
        ]
        
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
            self._log(f"  Created: {folder.relative_to(self.flight_dir)}")
    
    def suggest_name(self):
        """Предлагает название склада на основе папки"""
        if self.flight_dir:
            # Пытаемся извлечь название из пути
            folder_name = self.flight_dir.name
            # Убираем стандартные префиксы DJI
            if folder_name.startswith('DJI_'):
                # Пытаемся найти более описательное имя
                parent = self.flight_dir.parent
                if parent.name != 'DCIM':
                    suggested = parent.name
                else:
                    suggested = folder_name.replace('DJI_', '').replace('_', ' ')[:20]
            else:
                suggested = folder_name[:30]
            
            # Очищаем от специальных символов
            suggested = suggested.replace('_', ' ').replace('-', ' ').strip()
            if suggested:
                self.warehouse_name.set(suggested)
                self._log(f"Suggested name: {suggested}")
        else:
            # Используем стандартное название
            self.warehouse_name.set("Warehouse_1")
    
    def open_orthomosaic_map(self):
        """Открывает карту ортофотоплана для выделения областей"""
        if not self.flight_dir:
            messagebox.showwarning('Warning', 'Select flight folder first')
            return
        
        self._log("Opening orthomosaic map...")
        
        # Создаем viewer
        viewer = OrthomosaicViewerGUI(self.flight_dir)
        
        # Проверяем существование ортофотоплана
        ortho_path = self.flight_dir / 'processed' / 'orthomosaic' / 'thermal_orthomosaic.tif'
        if not ortho_path.exists():
            self._log("Building orthomosaic (this may take a few minutes)...")
            ref_image = self.flight_dir / "DJI_20251103152428_0010_T.JPG"
            viewer.build_orthomosaic(ref_image if ref_image.exists() else None)
        
        # Создаем карту
        map_path = viewer.create_interactive_map()
        
        if map_path:
            self._log(f"Map created: {map_path.name}")
            self._log("Select regions on the map, then return here to process them.")
            viewer.open_map(map_path)
        else:
            messagebox.showerror('Error', 'Could not create map')
    
    def process_regions(self):
        """Обрабатывает выделенные области"""
        if not self.flight_dir:
            messagebox.showwarning('Warning', 'Select flight folder first')
            return
        
        warehouse_name = self.warehouse_name.get().strip()
        if not warehouse_name:
            messagebox.showwarning('Warning', 'Enter warehouse name')
            return
        
        self._log(f"Processing warehouse: {warehouse_name}")
        self._log("This feature will process selected regions from the map...")
        
        # TODO: Загрузить сохраненные полигоны из карты и обработать их
        messagebox.showinfo('Info', 
            f'Processing will start for warehouse "{warehouse_name}".\n'
            f'Selected regions will be divided into layers with 3m spacing.')
    
    def _log(self, text: str):
        """Добавляет текст в лог"""
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.update_idletasks()


def main():
    """Главная функция"""
    app = WarehouseNamingGUI()
    app.mainloop()


if __name__ == '__main__':
    main()

