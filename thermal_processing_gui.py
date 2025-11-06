"""GUI для обработки термальных фотографий со срезами"""
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading

from encoding_utils import setup_utf8_encoding
setup_utf8_encoding()

from thermal_scale_processor import ThermalScaleProcessor


class ThermalProcessingGUI(tk.Tk):
    """GUI для обработки термальных фотографий"""
    
    def __init__(self):
        super().__init__()
        self.title('VGK Thermo Analyzer')
        self.geometry('800x700')
        self.resizable(False, False)
        
        self.flight_dir = None
        self.processor = ThermalScaleProcessor()
        self.gain_mode_var = tk.StringVar(value='high')
        self.use_custom_output = tk.BooleanVar(value=False)
        self.output_folder_var = tk.StringVar()
        
        self._set_window_icon()
        self._create_widgets()

    def _set_window_icon(self):
        try:
            base_path = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
            icon_path = base_path / 'assets' / 'yavgk_icon.ico'
            if icon_path.exists():
                self.iconbitmap(str(icon_path))
        except Exception:
            pass
    
    def _create_widgets(self):
        """Создает интерфейс GUI"""
        frm = ttk.Frame(self, padding=20)
        frm.pack(fill='both', expand=True)
        
        # Заголовок
        title_label = ttk.Label(frm, text='VGK Thermo Analyzer', 
                               font=('Arial', 18, 'bold'))
        title_label.pack(pady=10)
        
        # Выбор папки полета
        folder_label = ttk.Label(frm, text='Папка полёта:', font=('Arial', 11))
        folder_label.pack(anchor='w', pady=(10, 5))
        
        folder_frame = ttk.Frame(frm)
        folder_frame.pack(fill='x', pady=5)
        
        self.folder_var = tk.StringVar()
        self.folder_entry = ttk.Entry(folder_frame, textvariable=self.folder_var, width=70)
        self.folder_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))
        
        ttk.Button(folder_frame, text='Обзор...', command=self.pick_folder).pack(side='right')

        # Настройки gain mode
        gain_label = ttk.Label(frm, text='Режим усиления:', font=('Arial', 11))
        gain_label.pack(anchor='w', pady=(15, 5))

        gain_frame = ttk.Frame(frm)
        gain_frame.pack(anchor='w', pady=5)

        ttk.Radiobutton(
            gain_frame,
            text='High Gain (точность)',
            value='high',
            variable=self.gain_mode_var,
            command=self._on_gain_mode_changed
        ).pack(side='left', padx=(0, 10))

        ttk.Radiobutton(
            gain_frame,
            text='Low Gain (широкий диапазон)',
            value='low',
            variable=self.gain_mode_var,
            command=self._on_gain_mode_changed
        ).pack(side='left')
 
        # Дополнительные опции для сохранения
        output_label = ttk.Label(frm, text='Каталог сохранения:', font=('Arial', 11))
        output_label.pack(anchor='w', pady=(15, 5))

        output_wrapper = ttk.Frame(frm)
        output_wrapper.pack(fill='x', pady=5)

        self.output_check = ttk.Checkbutton(
            output_wrapper,
            text='Сохранять в другой каталог',
            variable=self.use_custom_output,
            command=self._toggle_output_folder
        )
        self.output_check.pack(anchor='w')

        output_path_frame = ttk.Frame(output_wrapper)
        output_path_frame.pack(fill='x', pady=(5, 0))

        self.output_entry = ttk.Entry(
            output_path_frame,
            textvariable=self.output_folder_var,
            width=70,
            state='disabled'
        )
        self.output_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))

        self.output_button = ttk.Button(
            output_path_frame,
            text='Обзор...',
            command=self.pick_output_folder,
            state='disabled'
        )
        self.output_button.pack(side='right')

        # Информация о найденных файлах
        self.info_label = ttk.Label(frm, text='', font=('Arial', 9), foreground='gray')
        self.info_label.pack(anchor='w', pady=5)
        
        # Разделитель
        ttk.Separator(frm, orient='horizontal').pack(fill='x', pady=20)
        
        # Кнопка обработки
        self.process_btn = ttk.Button(
            frm,
            text='Запустить обработку',
            command=self.process_thermal_images,
            state='disabled',
            width=30
        )
        self.process_btn.pack(pady=20)
        
        # Лог
        log_label = ttk.Label(frm, text='Лог:', font=('Arial', 10))
        log_label.pack(anchor='w', pady=(10, 5))
        
        log_frame = ttk.Frame(frm)
        log_frame.pack(fill='both', expand=True)
        
        self.log = tk.Text(log_frame, height=15, wrap='word', font=('Consolas', 9))
        self.log.pack(side='left', fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(log_frame, orient='vertical', command=self.log.yview)
        scrollbar.pack(side='right', fill='y')
        self.log.config(yscrollcommand=scrollbar.set)

    def _on_gain_mode_changed(self):
        mode = self.gain_mode_var.get()
        try:
            self.processor.set_gain_mode(mode)
        except ValueError as exc:
            messagebox.showwarning('Gain mode error', str(exc))
            self.gain_mode_var.set('high')
            self.processor.set_gain_mode('high')
            mode = 'high'
        self._log(f"Gain mode: {mode.upper()}")

    def _toggle_output_folder(self):
        is_enabled = self.use_custom_output.get()
        state = 'normal' if is_enabled else 'disabled'
        self.output_entry.config(state=state)
        self.output_button.config(state=state)
        if not is_enabled:
            self.output_folder_var.set('')
            self._log("Каталог сохранения: папка полёта")
 
    def pick_output_folder(self):
        directory = filedialog.askdirectory(title='Выберите каталог сохранения')
        if directory:
            self.output_folder_var.set(directory)
            self._log(f"Каталог сохранения: {directory}")

    def pick_folder(self):
        """Выбор папки полета"""
        d = filedialog.askdirectory(title='Выберите папку полёта')
        if d:
            self.flight_dir = Path(d)
            self.folder_var.set(str(self.flight_dir))
            
            # Ищем термофото
            thermal_files = list(self.flight_dir.glob("*_T.JPG"))
            
            if thermal_files:
                self.info_label.config(
                    text=f"Найдено {len(thermal_files)} термоизображений",
                    foreground='green'
                )
                self.process_btn.config(state='normal')
                self._log(f"Выбранная папка: {self.flight_dir.name}")
                self._log(f"Найдено {len(thermal_files)} термоизображений (*_T.JPG)")
            else:
                self.info_label.config(
                    text="Термоизображения не найдены (*_T.JPG)",
                    foreground='red'
                )
                self.process_btn.config(state='disabled')
                self._log("WARNING: Термоизображения не найдены в выбранной папке")
    
    def process_thermal_images(self):
        """Обрабатывает термальные изображения"""
        if not self.flight_dir:
            messagebox.showwarning('Предупреждение', 'Сначала выберите папку полёта')
            return
        
        # Проверяем наличие термофото
        thermal_files = list(self.flight_dir.glob("*_T.JPG"))
        if not thermal_files:
            messagebox.showwarning('Предупреждение', 'В папке нет термоизображений (*_T.JPG)')
            return
        
        # Блокируем кнопку
        self.process_btn.config(state='disabled')
        
        # Запускаем обработку в отдельном потоке
        thread = threading.Thread(target=self._run_processing, daemon=True)
        thread.start()
    
    def _run_processing(self):
        """Запускает обработку в отдельном потоке"""
        try:
            self._log("=" * 60)
            self._log("Запуск обработки термоизображений...")
            self._log("=" * 60)

            gain_mode = self.gain_mode_var.get().lower()
            if gain_mode not in {'high', 'low'}:
                gain_mode = 'high'
                self.gain_mode_var.set('high')
            self.processor.set_gain_mode(gain_mode)
            self._log(f"Выбран режим: {gain_mode.upper()}")
            
            # Создаем структуру папок
            if self.use_custom_output.get():
                custom_path = self.output_folder_var.get().strip()
                if not custom_path:
                    raise ValueError("Каталог сохранения не выбран.")
                output_dir = Path(custom_path) / 'processed'
            else:
                output_dir = self.flight_dir / 'processed'
            output_dir.mkdir(parents=True, exist_ok=True)
            (output_dir / '1.1').mkdir(exist_ok=True)
            (output_dir / '1.2').mkdir(exist_ok=True)
            
            self._log(f"Создана структура: {output_dir}")
            
            # Ищем эталонное изображение для калибровки
            reference_image = None
            thermal_files = list(self.flight_dir.glob("*_T.JPG"))
            if thermal_files:
                # Берем первое изображение как эталон
                reference_image = thermal_files[0]
                self._log(f"Референс для калибровки: {reference_image.name}")
            
            # Запускаем обработку
            self.processor.output_dir = output_dir
            summary = self.processor.process_directory(
                self.flight_dir,
                reference_image=reference_image
            )
            
            # Выводим результаты
            self._log("")
            self._log("=" * 60)
            self._log("Обработка завершена успешно!")
            self._log("=" * 60)
            total_photos = summary.get('processed_photos', summary.get('total_photos', 0))
            total_groups = summary.get('processed_groups', summary.get('total_groups', 0))
            warehouse_length = summary.get('warehouse_length_m')
            gain_mode_summary = summary.get('gain_mode', gain_mode)

            self._log(f"Обработано фото: {total_photos}")
            self._log(f"Групп: {total_groups}")
            if warehouse_length is not None:
                self._log(f"Протяжённость: {warehouse_length:.1f} м")
            else:
                self._log("Протяжённость: N/A")
            self._log(f"Использован режим: {gain_mode_summary.upper()}")
            self._log("")
            self._log("Результаты сохранены:")
            self._log(f"  - {output_dir / '1.1'} (аннотированные фото)")
            self._log(f"  - {output_dir / '1.2'} (отчёты)")
            self._log(f"    • {output_dir / '1.2' / 'scale_summary.txt'}")
            
            # Показываем сообщение об успехе
            success_message = (
                "Обработка завершена!\n\n"
                f"Фото: {total_photos}\n"
                f"Групп: {total_groups}\n"
                f"Режим: {gain_mode_summary.upper()}\n\n"
                "Результаты:\n"
                f"{output_dir / '1.1'} (изображения)\n"
                f"{output_dir / '1.2'} (отчёты)\n"
                f"scale_summary: {output_dir / '1.2' / 'scale_summary.txt'}"
            )

            self.after(0, lambda: messagebox.showinfo('Готово', success_message))
            
        except Exception as e:
            error_msg = f"Ошибка во время обработки: {str(e)}"
            self._log(error_msg)
            self._log("=" * 60)
            import traceback
            self._log(traceback.format_exc())
            
            self.after(0, lambda: messagebox.showerror('Ошибка', error_msg))
        finally:
            # Разблокируем кнопку
            self.after(0, lambda: self.process_btn.config(state='normal'))
    
    def _log(self, text: str):
        """Добавляет текст в лог"""
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.update_idletasks()


def main():
    """Главная функция"""
    app = ThermalProcessingGUI()
    app.mainloop()


if __name__ == '__main__':
    main()

