"""GUI для обработки термальных изображений с выбором участков (scale) для анализа"""
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from thermal_scale_processor import ThermalScaleProcessor
from gps_cluster_processor import GPSClusterProcessor
from thermal_orthomosaic_builder import ThermalOrthomosaicBuilder

# Setup UTF-8 encoding for Windows - safe version
from encoding_utils import setup_utf8_encoding
setup_utf8_encoding()


class ThermalScaleGUI(tk.Tk):
    """GUI для обработки термальных изображений с выбором участков"""
    
    def __init__(self):
        super().__init__()
        self.title('Thermal Scale Processor')
        self.geometry('900x700')
        self.resizable(True, True)
        
        self.folder_var = tk.StringVar()
        self.selected_scales = {}  # {scale_id: tk.BooleanVar}
        self.groups_data = {}  # Сохраненные данные групп
        
        self._create_widgets()
        
    def _create_widgets(self):
        """Создает интерфейс GUI"""
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill='both', expand=True)
        
        # Секция выбора папки
        row = 0
        ttk.Label(frm, text='Flight folder:').grid(row=row, column=0, sticky='w')
        ent = ttk.Entry(frm, textvariable=self.folder_var, width=80)
        ent.grid(row=row, column=1, sticky='we', padx=6)
        ttk.Button(frm, text='Browse...', command=self.pick_folder).grid(row=row, column=2)
        frm.columnconfigure(1, weight=1)
        
        row += 1
        self.info_label = ttk.Label(frm, text='No folder selected')
        self.info_label.grid(row=row, column=0, columnspan=3, sticky='w', pady=4)
        
        # Кнопка анализа и группировки
        row += 1
        self.analyze_btn = ttk.Button(frm, text='Analyze & Group', command=self.analyze_and_group)
        self.analyze_btn.grid(row=row, column=0, pady=8, sticky='w')
        
        # Секция выбора участков
        row += 1
        scale_frame = ttk.LabelFrame(frm, text='Select scales for processing', padding=8)
        scale_frame.grid(row=row, column=0, columnspan=3, sticky='nsew', pady=8)
        
        # Скроллируемый список участков
        scroll_frame = ttk.Frame(scale_frame)
        scroll_frame.pack(fill='both', expand=True)
        
        self.scales_listbox_frame = ttk.Frame(scroll_frame)
        self.scales_listbox_frame.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(scroll_frame, orient='vertical')
        scrollbar.pack(side='right', fill='y')
        
        self.scales_canvas = tk.Canvas(scroll_frame, yscrollcommand=scrollbar.set)
        self.scales_canvas.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.scales_canvas.yview)
        
        self.scales_inner_frame = ttk.Frame(self.scales_canvas)
        self.scales_canvas.create_window((0, 0), window=self.scales_inner_frame, anchor='nw')
        
        self.scales_inner_frame.bind('<Configure>', 
            lambda e: self.scales_canvas.configure(scrollregion=self.scales_canvas.bbox('all')))
        
        # Кнопки управления выбором
        btn_frame = ttk.Frame(scale_frame)
        btn_frame.pack(fill='x', pady=4)
        ttk.Button(btn_frame, text='Select All', command=self.select_all_scales).pack(side='left', padx=2)
        ttk.Button(btn_frame, text='Deselect All', command=self.deselect_all_scales).pack(side='left', padx=2)
        ttk.Button(btn_frame, text='Select scale1 only', command=self.select_scale1_only).pack(side='left', padx=2)
        
        frm.rowconfigure(row, weight=1)
        
        # Кнопки обработки
        row += 1
        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=row, column=0, columnspan=3, sticky='w', pady=8)
        
        self.process_btn = ttk.Button(btn_frame, text='Process Selected Scales', 
                                     command=self.process_selected, state='disabled')
        self.process_btn.pack(side='left', padx=2)
        
        self.build_ortho_btn = ttk.Button(btn_frame, text='Build Orthomosaic', 
                                          command=self.build_orthomosaic, state='disabled')
        self.build_ortho_btn.pack(side='left', padx=2)
        
        self.progress = ttk.Progressbar(frm, mode='indeterminate')
        self.progress.grid(row=row, column=1, columnspan=2, sticky='we', padx=6)
        
        # Лог
        row += 1
        log_label = ttk.Label(frm, text='Log:')
        log_label.grid(row=row, column=0, columnspan=3, sticky='w', pady=(8, 0))
        
        row += 1
        self.log = tk.Text(frm, height=12, wrap='word')
        self.log.grid(row=row, column=0, columnspan=3, sticky='nsew', pady=8)
        frm.rowconfigure(row, weight=1)
    
    def pick_folder(self):
        """Выбор папки полета"""
        d = filedialog.askdirectory(title='Select flight folder')
        if d:
            self.folder_var.set(d)
            self.info_label.config(text=f'Selected: {Path(d).name}')
    
    def analyze_and_group(self):
        """Анализ GPS координат и группировка фото"""
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning('Warning', 'Select flight folder')
            return
        
        input_dir = Path(folder)
        if not input_dir.exists():
            messagebox.showerror('Error', 'Folder does not exist')
            return
        
        self.analyze_btn.config(state='disabled')
        self.progress.start(12)
        
        threading.Thread(target=self._run_analysis, args=(input_dir,), daemon=True).start()
    
    def _run_analysis(self, input_dir: Path):
        """Запуск анализа в отдельном потоке"""
        try:
            self._log('Starting GPS analysis...')
            
            # Извлекаем GPS координаты
            cluster_processor = GPSClusterProcessor()
            gps_data = cluster_processor.extract_gps_from_images(input_dir)
            
            self._log(f'Found {len(gps_data)} photos with GPS coordinates')
            
            if len(gps_data) == 0:
                self._log('ERROR: No photos with GPS coordinates found')
                return
            
            # Анализируем протяженность
            analysis = cluster_processor.analyze_warehouse_length(gps_data)
            self._log(f'Warehouse length: {analysis["total_length_m"]:.1f} m')
            self._log(f'Average distance between photos: {analysis["avg_distance_between_photos"]:.1f} m')
            
            # Группируем по расстоянию
            groups = cluster_processor.cluster_by_distance(gps_data, max_distance_m=3.0)
            self._log(f'Created {len(groups)} groups')
            
            # Сохраняем данные групп
            self.groups_data = groups
            
            # Обновляем интерфейс выбора участков
            self.after(0, self._update_scales_list, groups)
            
            self._log('Analysis completed successfully')
            
        except Exception as e:
            self._log(f'ERROR: {e}')
            import traceback
            self._log(traceback.format_exc())
            messagebox.showerror('Error', str(e))
        finally:
            self.progress.stop()
            self.analyze_btn.config(state='normal')
    
    def _update_scales_list(self, groups: dict):
        """Обновляет список участков для выбора"""
        # Очищаем старые элементы
        for widget in self.scales_inner_frame.winfo_children():
            widget.destroy()
        
        self.selected_scales = {}
        
        # Создаем checkbox для каждой группы
        row = 0
        for scale_id, group_info in sorted(groups.items(), key=lambda x: int(x[0].replace('scale', ''))):
            var = tk.BooleanVar(value=(scale_id == 'scale1'))  # По умолчанию выбран scale1
            self.selected_scales[scale_id] = var
            
            # Информация о группе
            info_text = (f"{scale_id}: {group_info['photo_count']} photos, "
                        f"{group_info['length_m']:.1f} m, "
                        f"slices: {group_info['num_slices']}")
            
            checkbox = ttk.Checkbutton(
                self.scales_inner_frame,
                text=info_text,
                variable=var
            )
            checkbox.grid(row=row, column=0, sticky='w', padx=4, pady=2)
            row += 1
        
        # Обновляем скролл
        self.scales_inner_frame.update_idletasks()
        self.scales_canvas.configure(scrollregion=self.scales_canvas.bbox('all'))
        
            # Включаем кнопки обработки
        self.process_btn.config(state='normal')
        self.build_ortho_btn.config(state='normal')
    
    def select_all_scales(self):
        """Выбрать все участки"""
        for var in self.selected_scales.values():
            var.set(True)
    
    def deselect_all_scales(self):
        """Снять выбор со всех участков"""
        for var in self.selected_scales.values():
            var.set(False)
    
    def select_scale1_only(self):
        """Выбрать только scale1"""
        for scale_id, var in self.selected_scales.items():
            var.set(scale_id == 'scale1')
    
    def process_selected(self):
        """Обработка выбранных участков"""
        # Получаем список выбранных участков
        selected = [scale_id for scale_id, var in self.selected_scales.items() if var.get()]
        
        if not selected:
            messagebox.showwarning('Warning', 'Select at least one scale for processing')
            return
        
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning('Warning', 'Select flight folder')
            return
        
        input_dir = Path(folder)
        if not input_dir.exists():
            messagebox.showerror('Error', 'Folder does not exist')
            return
        
        self.process_btn.config(state='disabled')
        self.progress.start(12)
        
        threading.Thread(target=self._run_processing, args=(input_dir, selected), daemon=True).start()
    
    def _run_processing(self, input_dir: Path, selected_scales: list):
        """Запуск обработки выбранных участков"""
        try:
            self._log(f'Processing {len(selected_scales)} selected scales: {", ".join(selected_scales)}')
            
            # Находим эталонное изображение
            reference_image = None
            thermal_files = list(input_dir.glob("*_T.JPG"))
            if thermal_files:
                reference_image = thermal_files[0]
            
            # Создаем процессор
            processor = ThermalScaleProcessor()
            
            # Обрабатываем только выбранные группы
            result = processor.process_selected_groups(
                input_dir, 
                selected_scales,
                reference_image
            )
            
            self._log(f'Processing completed!')
            self._log(f'  Processed groups: {len(selected_scales)}')
            self._log(f'  Output directory: {processor.output_dir}')
            
            messagebox.showinfo('Success', 
                f'Processed {len(selected_scales)} scales.\n'
                f'Results saved to: {processor.output_dir}')
            
        except Exception as e:
            self._log(f'ERROR: {e}')
            import traceback
            self._log(traceback.format_exc())
            messagebox.showerror('Error', str(e))
        finally:
            self.progress.stop()
            self.process_btn.config(state='normal')
    
    def build_orthomosaic(self):
        """Создание ортофотоплана"""
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning('Warning', 'Select flight folder')
            return
        
        input_dir = Path(folder)
        if not input_dir.exists():
            messagebox.showerror('Error', 'Folder does not exist')
            return
        
        self.build_ortho_btn.config(state='disabled')
        self.progress.start(12)
        
        threading.Thread(target=self._run_orthomosaic_build, args=(input_dir,), daemon=True).start()
    
    def _run_orthomosaic_build(self, input_dir: Path):
        """Запуск создания ортофотоплана"""
        try:
            self._log('Building thermal orthomosaic...')
            
            # Находим эталонное изображение для калибровки
            reference_image = None
            thermal_files = list(input_dir.glob("*_T.JPG"))
            if thermal_files:
                reference_image = thermal_files[0]
            
            # Создаем калибровку цветов
            from thermal_color_calibrator import ThermalColorCalibrator
            calibrator = ThermalColorCalibrator()
            color_mapping = None
            
            if reference_image and reference_image.exists():
                reference_temps = {
                    'deep_purple': -3.4,
                    'purple': -2.7,
                    'orange': 15.0,
                    'yellow': 18.0
                }
                color_mapping = calibrator.calibrate_from_reference(reference_image, reference_temps)
                self._log(f'Color calibration loaded from: {reference_image.name}')
            
            # Создаем ортофотоплан
            output_dir = input_dir / 'processed' / 'orthomosaic'
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / 'thermal_orthomosaic.tif'
            
            builder = ThermalOrthomosaicBuilder(color_mapping=color_mapping)
            result = builder.build_thermal_orthomosaic(input_dir, output_path, color_mapping=color_mapping)
            
            if result:
                self._log(f'Orthomosaic saved successfully!')
                self._log(f'  Path: {result}')
                messagebox.showinfo('Success', f'Orthomosaic saved to:\n{result}')
            else:
                self._log('ERROR: Failed to build orthomosaic')
                messagebox.showerror('Error', 'Failed to build orthomosaic')
            
        except ImportError as e:
            self._log(f'ERROR: Missing dependencies: {e}')
            self._log('Install: pip install rasterio pyproj')
            messagebox.showerror('Error', f'Missing dependencies:\n{str(e)}\n\nInstall: pip install rasterio pyproj')
        except Exception as e:
            self._log(f'ERROR: {e}')
            import traceback
            self._log(traceback.format_exc())
            messagebox.showerror('Error', str(e))
        finally:
            self.progress.stop()
            self.build_ortho_btn.config(state='normal')
    
    def _log(self, text: str):
        """Добавляет текст в лог"""
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.update_idletasks()


def main():
    app = ThermalScaleGUI()
    app.mainloop()


if __name__ == '__main__':
    main()

