def style_ui(self):
    self.theme.setText(
        self.t("Claro", "Light") if self.dark else self.t("Oscuro", "Dark")
    )
    bg, card, ink, border, hover, accent = (
        ("#101920", "#192630", "#edf7fa", "#364957", "#254753", "#68e5cf")
        if self.dark
        else ("#f1f5f6", "#ffffff", "#142f39", "#d5e1e4", "#d7f3ef", "#007868")
    )
    muted = "#b7cdd4" if self.dark else "#48616c"
    focus = "#ffc76b" if self.dark else "#994600"
    self.setStyleSheet(
        f"""
        QMainWindow,#canvas,QDialog,QMessageBox{{background:{bg}}}
        QWidget{{color:{ink};font-size:11pt;selection-background-color:#087468;selection-color:white}}
        #side,QTableWidget,#empty,QListWidget,QPlainTextEdit,QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox,QPushButton,QComboBox QAbstractItemView{{background:{card};border:1px solid {border};border-radius:8px;padding:7px}}
        #brand{{font-size:22pt;font-weight:bold;color:{accent}}}
        #heading{{font-size:15pt;font-weight:bold}}
        #empty{{color:{accent};border:2px dashed {border};font-size:16px;padding:24px}}
        QHeaderView::section:horizontal{{text-align:left}}
        QComboBox::drop-down{{width:21px;border:none}}
        QDoubleSpinBox::up-button,QDoubleSpinBox::down-button{{border:none;width:20px}}
        QCheckBox::indicator,QListWidget::indicator{{width:14px;height:14px;border-radius:4px;background:{card};border:1px solid {muted}}}
        QCheckBox::indicator:checked,QListWidget::indicator:checked{{background:{accent};border:3px double {card}}}
        QPushButton{{padding:8px 12px;font-weight:600}}
        QPushButton:hover,QPushButton:focus{{background:{hover};border-color:{accent}}}
        QPushButton:disabled{{color:{muted};background:{bg}}}
        #primary:enabled,#add:enabled{{background:#00776b;color:white;padding:12px 25px}}
        #primary:hover,#add:hover{{background:#006055}}
        QProgressBar{{background:{border};border:none;max-height:8px;min-height:8px;border-radius:4px}}
        QProgressBar::chunk{{background:{accent};border-radius:4px}}
        #emptyTitle{{font-size:17pt;color:{accent};font-weight:bold}}
        QHeaderView::section{{background:{bg};color:{ink};padding:8px;border:none;font-weight:bold}}
        QTableWidget::item{{padding:5px;border-bottom:1px solid {border}}}
        QTableWidget::item:selected{{background:{hover};color:{ink}}}
        #hint {{font-size:10pt;color:{muted}}}
        QToolTip {{background:{card};color:{ink};border:1px solid {border};padding:6px}}
        #primary:focus,#add:focus,QPushButton:focus,QTableWidget:focus,QComboBox:focus,QLineEdit:focus,QAbstractSpinBox:focus,QPlainTextEdit:focus {{border:2px solid {focus}}}
        """
    )
