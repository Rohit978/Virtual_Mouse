import random
import math
from PySide6.QtCore import Qt, QTimer, QRect, QPoint, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient, QRadialGradient, QPainterPath
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PySide6.QtCore import Qt

class SnakeGame(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Snake Game - Hand Controlled")
        self.setFixedSize(700, 750)
        
        self.grid_size = 20
        self.cell_size = 28
        self.grid_width = self.grid_size
        self.grid_height = self.grid_size
        
        self.base_speed = 120
        self.current_speed = self.base_speed
        
        self.paused = False
        self.game_over = False
        self.waiting_for_first_input = True
        
        self.snake_set = set()
        self.food_animation = 0.0
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.game_loop)
        self.timer.setInterval(self.current_speed)
        
        self.reset_game()
        
        self.setStyleSheet("""
            QWidget {
                background-color: #0a0e27;
            }
            QLabel {
                background: transparent;
            }
        """)
        
        self.setup_ui()
        
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.update_animation)
        self.animation_timer.setInterval(50)
        self.animation_timer.start()
        
        self.setFocusPolicy(Qt.StrongFocus)
        self.last_update_time = 0
        self.food_animation = 0.0
        
    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        
        header = QLabel("🐍 SNAKE GAME")
        header.setStyleSheet("""
            color: #00ff88;
            font-size: 28px;
            font-weight: bold;
            background: transparent;
            padding: 10px;
        """)
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        self.score_label = QLabel("Score: 0")
        self.score_label.setStyleSheet("""
            color: #ffffff;
            font-size: 20px;
            font-weight: bold;
            background: transparent;
            padding: 5px;
        """)
        self.score_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.score_label)
        
        self.high_score_label = QLabel("High Score: 0")
        self.high_score_label.setStyleSheet("""
            color: #888;
            font-size: 14px;
            background: transparent;
        """)
        self.high_score_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.high_score_label)
        
        self.status_label = QLabel("Move your hand to control the snake")
        self.status_label.setStyleSheet("""
            color: #4a9eff;
            font-size: 13px;
            background: transparent;
            padding: 5px;
        """)
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)
        
        self.control_hint = QLabel("⚠️ Start camera first! (Or use Arrow Keys/WASD)")
        self.control_hint.setStyleSheet("""
            color: #ffaa00;
            font-size: 11px;
            background: transparent;
            padding: 3px;
        """)
        self.control_hint.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.control_hint)
        
        self.setLayout(layout)
        
        try:
            self.high_score = int(open("snake_highscore.txt", "r").read().strip())
        except:
            self.high_score = 0
        self.update_high_score_display()
        
    def update_high_score_display(self):
        self.high_score_label.setText(f"High Score: {self.high_score}")
        
    def save_high_score(self):
        if self.score > self.high_score:
            self.high_score = self.score
            try:
                with open("snake_highscore.txt", "w") as f:
                    f.write(str(self.high_score))
            except:
                pass
            self.update_high_score_display()
        
    def reset_game(self):
        self.snake = [(self.grid_width // 2, self.grid_height // 2)]
        self.snake_set = {self.snake[0]}
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.score = 0
        self.food = self.generate_food()
        self.game_over = False
        self.paused = False
        self.waiting_for_first_input = True
        self.current_speed = self.base_speed
        if hasattr(self, 'timer') and self.timer is not None:
            self.timer.setInterval(self.current_speed)
        self.food_animation = 0.0
        if hasattr(self, 'score_label'):
            self.score_label.setText(f"Score: {self.score}")
        if hasattr(self, 'status_label'):
            self.status_label.setText("Press Arrow Keys/WASD or move hand to start!")
            self.status_label.setStyleSheet("""
                color: #ffaa00;
                font-size: 13px;
                font-weight: bold;
                background: transparent;
            """)
        
    def generate_food(self):
        available = []
        for x in range(self.grid_width):
            for y in range(self.grid_height):
                if (x, y) not in self.snake_set:
                    available.append((x, y))
        if available:
            return random.choice(available)
        return (0, 0)
    
    def set_direction(self, direction):
        if self.game_over:
            return
        
        if self.waiting_for_first_input:
            self.waiting_for_first_input = False
            self.paused = False
            if hasattr(self, 'status_label'):
                self.status_label.setText("Game Active! Use Arrow Keys/WASD or move hand")
                self.status_label.setStyleSheet("""
                    color: #00ff88;
                    font-size: 13px;
                    font-weight: bold;
                    background: transparent;
                """)
        
        if self.paused:
            return
            
        dx, dy = direction
        current_dx, current_dy = self.direction
        
        if (dx, dy) == (-current_dx, -current_dy):
            return
        
        self.next_direction = direction
        
    def keyPressEvent(self, event):
        if not self.game_over:
            if event.key() == Qt.Key_Up or event.key() == Qt.Key_W:
                self.set_direction((0, -1))
                event.accept()
            elif event.key() == Qt.Key_Down or event.key() == Qt.Key_S:
                self.set_direction((0, 1))
                event.accept()
            elif event.key() == Qt.Key_Left or event.key() == Qt.Key_A:
                self.set_direction((-1, 0))
                event.accept()
            elif event.key() == Qt.Key_Right or event.key() == Qt.Key_D:
                self.set_direction((1, 0))
                event.accept()
            elif event.key() == Qt.Key_Space:
                self.toggle_pause()
                event.accept()
        if event.key() == Qt.Key_R:
            self.restart()
            event.accept()
        super().keyPressEvent(event)
    
    def showEvent(self, event):
        super().showEvent(event)
        self.setFocus()
        self.raise_()
        self.activateWindow()
    
    def handle_hand_direction(self, hand_x_norm, hand_y_norm):
        if self.game_over or self.paused:
            return
            
        center_x, center_y = 0.5, 0.5
        dx = hand_x_norm - center_x
        dy = hand_y_norm - center_y
        
        threshold = 0.10
        
        abs_dx = abs(dx)
        abs_dy = abs(dy)
        
        if abs_dx < threshold and abs_dy < threshold:
            return
        
        if abs_dx > abs_dy:
            if dx > threshold:
                self.set_direction((1, 0))
            elif dx < -threshold:
                self.set_direction((-1, 0))
        else:
            if dy > threshold:
                self.set_direction((0, 1))
            elif dy < -threshold:
                self.set_direction((0, -1))
    
    def toggle_pause(self):
        if not self.game_over:
            self.paused = not self.paused
            if self.paused:
                self.status_label.setText("⏸ PAUSED - Pinch to resume")
                self.status_label.setStyleSheet("""
                    color: #ffaa00;
                    font-size: 14px;
                    font-weight: bold;
                    background: transparent;
                """)
            else:
                self.status_label.setText("Move your hand to control the snake")
                self.status_label.setStyleSheet("""
                    color: #4a9eff;
                    font-size: 13px;
                    background: transparent;
                """)
    
    def restart(self):
        self.save_high_score()
        self.reset_game()
        if not self.timer.isActive():
            self.timer.start()
        self.setFocus()
        self.raise_()
        self.activateWindow()
    
    def start_game(self):
        self.reset_game()
        if not self.timer.isActive():
            self.timer.start()
        self.setFocus()
        self.raise_()
        self.activateWindow()
        self.update()
    
    def stop_game(self):
        self.timer.stop()
        self.save_high_score()
    
    def update_animation(self):
        self.food_animation += 0.1
        if self.food_animation > math.pi * 2:
            self.food_animation = 0.0
        if not self.paused and not self.game_over:
            self.update()
    
    def game_loop(self):
        if self.paused or self.game_over or self.waiting_for_first_input:
            return
        
        self.direction = self.next_direction
        
        head_x, head_y = self.snake[0]
        dx, dy = self.direction
        new_head = (head_x + dx, head_y + dy)
        
        new_x, new_y = new_head
        
        if new_x < 0:
            new_x = self.grid_width - 1
        elif new_x >= self.grid_width:
            new_x = 0
        
        if new_y < 0:
            new_y = self.grid_height - 1
        elif new_y >= self.grid_height:
            new_y = 0
        
        new_head = (new_x, new_y)
        
        if new_head in self.snake_set:
            self.game_over = True
            self.timer.stop()
            self.save_high_score()
            self.status_label.setText(f"💀 GAME OVER! Score: {self.score} - Two fingers to restart")
            self.status_label.setStyleSheet("""
                color: #ff4444;
                font-size: 15px;
                font-weight: bold;
                background: transparent;
            """)
            self.update()
            return
        
        self.snake.insert(0, new_head)
        self.snake_set.add(new_head)
        
        if new_head == self.food:
            self.score += 10
            self.score_label.setText(f"Score: {self.score}")
            
            speed_reduction = max(5, self.score // 50)
            self.current_speed = max(60, self.base_speed - speed_reduction)
            self.timer.setInterval(self.current_speed)
            
            self.food = self.generate_food()
        else:
            tail = self.snake.pop()
            self.snake_set.remove(tail)
        
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        
        game_area_width = self.grid_width * self.cell_size
        game_area_height = self.grid_height * self.cell_size
        offset_x = (self.width() - game_area_width) // 2
        offset_y = 180
        
        bg_gradient = QLinearGradient(0, 0, 0, self.height())
        bg_gradient.setColorAt(0, QColor(10, 14, 39))
        bg_gradient.setColorAt(1, QColor(5, 8, 20))
        painter.fillRect(0, 0, self.width(), self.height(), QBrush(bg_gradient))
        
        border_rect = QRect(offset_x - 3, offset_y - 3, game_area_width + 6, game_area_height + 6)
        border_gradient = QLinearGradient(border_rect.topLeft(), border_rect.bottomRight())
        border_gradient.setColorAt(0, QColor(0, 255, 136))
        border_gradient.setColorAt(1, QColor(74, 158, 255))
        painter.setPen(QPen(QBrush(border_gradient), 3))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(border_rect, 8, 8)
        
        game_bg = QRect(offset_x, offset_y, game_area_width, game_area_height)
        painter.fillRect(game_bg, QColor(15, 20, 40))
        
        painter.setPen(QPen(QColor(30, 35, 55), 0.5))
        for x in range(self.grid_width + 1):
            painter.drawLine(
                offset_x + x * self.cell_size,
                offset_y,
                offset_x + x * self.cell_size,
                offset_y + game_area_height
            )
        for y in range(self.grid_height + 1):
            painter.drawLine(
                offset_x,
                offset_y + y * self.cell_size,
                offset_x + game_area_width,
                offset_y + y * self.cell_size
            )
        
        painter.setPen(Qt.NoPen)
        
        for i, (x, y) in enumerate(self.snake):
            cell_rect = QRect(
                offset_x + x * self.cell_size + 1,
                offset_y + y * self.cell_size + 1,
                self.cell_size - 2,
                self.cell_size - 2
            )
            
            if i == 0:
                head_gradient = QRadialGradient(
                    cell_rect.center(),
                    self.cell_size // 2
                )
                head_gradient.setColorAt(0, QColor(0, 255, 136))
                head_gradient.setColorAt(1, QColor(0, 200, 100))
                painter.setBrush(QBrush(head_gradient))
            else:
                body_gradient = QLinearGradient(
                    cell_rect.topLeft(),
                    cell_rect.bottomRight()
                )
                intensity = max(100, 200 - (i * 2))
                body_gradient.setColorAt(0, QColor(0, intensity, intensity // 2))
                body_gradient.setColorAt(1, QColor(0, intensity - 20, (intensity - 20) // 2))
                painter.setBrush(QBrush(body_gradient))
            
            painter.drawRoundedRect(cell_rect, 4, 4)
            
            if i == 0:
                eye_size = 3
                eye_offset = 6
                painter.setBrush(QColor(255, 255, 255))
                painter.drawEllipse(
                    cell_rect.center().x() - eye_offset - eye_size // 2,
                    cell_rect.center().y() - eye_size // 2,
                    eye_size, eye_size
                )
                painter.drawEllipse(
                    cell_rect.center().x() + eye_offset - eye_size // 2,
                    cell_rect.center().y() - eye_size // 2,
                    eye_size, eye_size
                )
        
        food_size = self.cell_size - 8
        food_x = offset_x + self.food[0] * self.cell_size + 4
        food_y = offset_y + self.food[1] * self.cell_size + 4
        
        pulse = abs(math.sin(self.food_animation)) * 0.15 + 0.85
        food_radius = int(food_size * pulse / 2)
        
        food_gradient = QRadialGradient(
            food_x + food_size // 2,
            food_y + food_size // 2,
            food_radius
        )
        food_gradient.setColorAt(0, QColor(255, 100, 100))
        food_gradient.setColorAt(0.7, QColor(255, 50, 50))
        food_gradient.setColorAt(1, QColor(200, 0, 0))
        painter.setBrush(QBrush(food_gradient))
        painter.drawEllipse(
            food_x + (food_size - food_radius * 2) // 2,
            food_y + (food_size - food_radius * 2) // 2,
            food_radius * 2,
            food_radius * 2
        )
        
        if self.game_over:
            overlay = QRect(0, 0, self.width(), self.height())
            painter.fillRect(overlay, QColor(0, 0, 0, 180))
            
            painter.setPen(QPen(QColor(255, 68, 68), 3))
            painter.setFont(QFont("Arial", 32, QFont.Bold))
            game_over_rect = QRect(0, self.height() // 2 - 60, self.width(), 80)
            painter.drawText(game_over_rect, Qt.AlignCenter, "GAME OVER")
            
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            painter.setFont(QFont("Arial", 18, QFont.Normal))
            score_rect = QRect(0, self.height() // 2 + 30, self.width(), 40)
            painter.drawText(score_rect, Qt.AlignCenter, f"Final Score: {self.score}")
