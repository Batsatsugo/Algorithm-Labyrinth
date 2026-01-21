import random
import math
from collections import deque
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable
from pathlib import Path

from PIL import Image, ImageTk

try:
	import pygame
except Exception:  
	pygame = None


class HanoiApp:
	def __init__(self, root: tk.Toplevel | tk.Tk, on_exit: Callable[[], None] | None = None) -> None:
		self.root = root
		self.root.title("Tower of Hanoi")
		self.root.resizable(True, True)
		try:
			self.root.state("zoomed")
		except tk.TclError:
			self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
		self.on_exit = on_exit

		self.disk_entry_var = tk.StringVar(value="4")
		self.status_var = tk.StringVar(value="Moves: 0")
		self.mode_var = tk.StringVar(value="Simulation")
		self.speed_var = tk.StringVar(value="Normal")
		self.arrangement_var = tk.StringVar(value="Standard")
		self.random_info_var = tk.StringVar(value="")
		self.randomized_input: list[int] | None = None

		self._build_controls()
		self._build_canvas()

		self.max_disks = 8
		self.disk_height = 20
		self.base_width = 220
		self.width_step = 20

		self.towers = {"A": [], "B": [], "C": []}
		self.current_disk_count = 8
		self.disk_items: dict[int, tuple[int, int]] = {}
		self.moves: list[tuple[str, str]] = []
		self.move_index = 0
		self.total_moves = 0
		self.current_move: dict[str, object] | None = None
		self.is_manual = False
		self.manual_moves = 0
		self.manual_goal = 0
		self.selected_peg: str | None = None
		self.animation_job: str | None = None
		self.allow_larger_on_smaller = False

		self.animation_speed = 14
		self.animation_delay = 25

		self.peg_positions = {
			"A": self.canvas_width * 0.2,
			"B": self.canvas_width * 0.5,
			"C": self.canvas_width * 0.8,
		}

		self._reset_towers(8)
		self._setup_scene()

	def _build_controls(self) -> None:
		header_frame = ttk.Frame(self.root, padding=(10, 10, 10, 5))
		header_frame.pack(fill=tk.X)

		ttk.Label(header_frame, text="Disks (1-8):").pack(side=tk.LEFT)
		disk_entry = ttk.Entry(header_frame, width=5, textvariable=self.disk_entry_var)
		disk_entry.pack(side=tk.LEFT, padx=(5, 15))

		if self.on_exit:
			ttk.Button(header_frame, text="Back to Menu", command=self._on_back).pack(side=tk.LEFT, padx=(0, 15))

		ttk.Label(header_frame, textvariable=self.status_var).pack(side=tk.RIGHT)

		self.action_frame = ttk.Frame(self.root, padding=(10, 5, 10, 10))
		ttk.Label(self.action_frame, text="Mode:").pack(side=tk.LEFT)
		mode_combobox = ttk.Combobox(self.action_frame, width=14, textvariable=self.mode_var, values=["Simulation", "Manual Play"], state="readonly")
		mode_combobox.pack(side=tk.LEFT, padx=(5, 20))
		mode_combobox.current(0)

		ttk.Label(self.action_frame, text="Speed:").pack(side=tk.LEFT)
		self.speed_selector = ttk.Combobox(self.action_frame, width=8, textvariable=self.speed_var, values=["Slow", "Normal", "Fast"], state="readonly")
		self.speed_selector.pack(side=tk.LEFT, padx=(5, 20))
		self.speed_selector.current(1)

		ttk.Label(self.action_frame, text="Arrangement:").pack(side=tk.LEFT)
		self.arrangement_selector = ttk.Combobox(
			self.action_frame,
			width=12,
			textvariable=self.arrangement_var,
			values=["Standard", "Randomized"],
			state="readonly",
		)
		self.arrangement_selector.pack(side=tk.LEFT, padx=(5, 20))
		self.arrangement_selector.current(0)

		self.start_button = ttk.Button(self.action_frame, text="Start", command=self._on_start)
		self.start_button.pack(side=tk.LEFT, padx=(0, 10))

		self.stop_button = ttk.Button(self.action_frame, text="Stop", command=self._on_stop, state=tk.DISABLED)
		self.stop_button.pack(side=tk.LEFT)

		info_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
		info_frame.pack(fill=tk.X)
		ttk.Label(info_frame, textvariable=self.random_info_var, wraplength=720, justify=tk.LEFT).pack(anchor=tk.W)

	def _build_canvas(self) -> None:
		self.canvas_width = 760
		self.canvas_height = 520
		self.canvas = tk.Canvas(self.root, width=self.canvas_width, height=self.canvas_height, bg="#d9d9e9", highlightthickness=0)
		self.canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 15))
		self.canvas.bind("<Button-1>", self._on_canvas_click)
		self.canvas.bind("<Configure>", self._on_canvas_resize)
		self.base_y = self.canvas_height - 200
		self.peg_top = 70
		self.lift_top = self.peg_top - 20
		self.action_frame.pack(fill=tk.X, padx=10, pady=(0, 15))

	def _on_canvas_resize(self, event: tk.Event) -> None:
		new_width = int(getattr(event, "width", 0) or 0)
		new_height = int(getattr(event, "height", 0) or 0)
		if new_width <= 1 or new_height <= 1:
			return
		if new_width == self.canvas_width and new_height == self.canvas_height:
			return
		self.canvas_width = new_width
		self.canvas_height = new_height
		self.base_y = max(self.canvas_height - 200, self.peg_top + self.disk_height * (self.max_disks + 2))
		self.peg_positions = {
			"A": self.canvas_width * 0.2,
			"B": self.canvas_width * 0.5,
			"C": self.canvas_width * 0.8,
		}
		self.canvas.delete("background")
		self._draw_background()
		for peg, disks in self.towers.items():
			for level, disk in enumerate(disks):
				if disk in self.disk_items:
					self._position_disk(disk, peg, level)

	def _reset_towers(self, disks: int, arrangement: str | None = None) -> None:
		self.current_disk_count = disks
		choice = arrangement
		if choice is None:
			if hasattr(self, "arrangement_var"):
				choice = self.arrangement_var.get()
			else:
				choice = "Standard"
		self.allow_larger_on_smaller = False
		if choice == "Randomized":
			self._reset_random_towers(disks)
		else:
			self._reset_standard_towers(disks)

	def _reset_standard_towers(self, disks: int) -> None:
		self.towers = {
			"A": list(range(disks, 0, -1)),
			"B": [],
			"C": [],
		}
		self.randomized_input = None
		self.random_info_var.set("Standard arrangement (top → bottom): " + ", ".join(str(d) for d in range(1, disks + 1)))

	def _reset_random_towers(self, disks: int) -> None:
		random_order = list(range(1, disks + 1))
		random.shuffle(random_order)
		self.randomized_input = random_order.copy()
		self.towers = {
			"A": list(reversed(random_order)),
			"B": [],
			"C": [],
		}
		self.random_info_var.set("Peg A randomized (top → bottom): " + ", ".join(str(d) for d in self.randomized_input))

	def _state_from_towers(self) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
		return tuple(tuple(self.towers[peg]) for peg in ("A", "B", "C"))

	@staticmethod
	def _successor_states(
		state: tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]
	) -> list[tuple[tuple[str, str], tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]]]:
		peg_names = ("A", "B", "C")
		results: list[tuple[tuple[str, str], tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]]] = []
		for src_idx, src_stack in enumerate(state):
			if not src_stack:
				continue
			disk = src_stack[-1]
			for dst_idx, dst_stack in enumerate(state):
				if dst_idx == src_idx:
					continue
				if dst_stack and dst_stack[-1] < disk:
					continue
				temp_state = [list(stack) for stack in state]
				temp_state[src_idx].pop()
				temp_state[dst_idx].append(disk)
				results.append(((peg_names[src_idx], peg_names[dst_idx]), tuple(tuple(stack) for stack in temp_state)))
		return results

	def _solve_from_state(
		self,
		start_state: tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]],
		goal_state: tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]],
	) -> list[tuple[str, str]]:
		if start_state == goal_state:
			return []

		queue: deque[tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]] = deque([start_state])
		parents: dict[tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]], tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]] | None] = {start_state: None}
		moves: dict[tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]], tuple[str, str] | None] = {start_state: None}

		while queue:
			current = queue.popleft()
			if current == goal_state:
				break
			for move, next_state in self._successor_states(current):
				if next_state in parents:
					continue
				parents[next_state] = current
				moves[next_state] = move
				queue.append(next_state)

		if goal_state not in parents:
			return []

		path: list[tuple[str, str]] = []
		state = goal_state
		while state != start_state:
			move = moves[state]
			if move is None:
				break
			path.append(move)
			state = parents[state]

		path.reverse()
		return path

	def _setup_scene(self) -> None:
		self.canvas.delete("all")
		self._draw_background()
		self.disk_items.clear()
		for peg, disks in self.towers.items():
			for level, disk in enumerate(disks):
				self._create_disk(disk, peg, level)

	def _draw_background(self) -> None:
		table_top = 24
		leg_width = 46
		leg_height = 110
		leg_y0 = self.base_y + table_top
		leg_y1 = leg_y0 + leg_height
		for leg_x in (140, self.canvas_width - 140 - leg_width):
			self.canvas.create_rectangle(leg_x, leg_y0, leg_x + leg_width, leg_y1, fill="#8b4213", outline="", tags=("background",))
		self.canvas.create_rectangle(30, self.base_y, self.canvas_width - 30, self.base_y + table_top, fill="#b65b13", outline="", tags=("background",))
		shaft_bottom = self.base_y
		shaft_top = self.peg_top
		for _, x_pos in self.peg_positions.items():
			self.canvas.create_rectangle(x_pos - 6, shaft_top, x_pos + 6, shaft_bottom, fill="#1c3d72", outline="", tags=("background",))

	def _create_disk(self, disk_size: int, peg: str, level: int) -> None:
		width = self._disk_width(disk_size)
		top = self._level_to_top(level)
		center_x = self.peg_positions[peg]
		rect = self.canvas.create_rectangle(center_x - width / 2, top, center_x + width / 2, top + self.disk_height, fill=self._disk_color(disk_size), outline="#333")
		text = self.canvas.create_text(center_x, top + self.disk_height / 2, text=str(disk_size), fill="white")
		self.disk_items[disk_size] = (rect, text)

	def _position_disk(self, disk_size: int, peg: str, level: int) -> None:
		width = self._disk_width(disk_size)
		top = self._level_to_top(level)
		center_x = self.peg_positions[peg]
		rect_id, text_id = self.disk_items[disk_size]
		self.canvas.coords(rect_id, center_x - width / 2, top, center_x + width / 2, top + self.disk_height)
		self.canvas.coords(text_id, center_x, top + self.disk_height / 2)

	def _disk_width(self, disk_size: int) -> float:
		return self.base_width - (self.current_disk_count - disk_size) * self.width_step

	def _level_to_top(self, level: int) -> float:
		return self.base_y - (level + 1) * self.disk_height

	def _disk_color(self, disk_size: int) -> str:
		palette = ["#5b8def", "#8f7cf4", "#f77ac9", "#ff9c6a", "#ffd166", "#7bd389", "#4ac0a4", "#38b4d2"]
		return palette[(disk_size - 1) % len(palette)]

	def _apply_speed_selection(self) -> None:
		speed_map = {
			"Slow": (8, 40),
			"Normal": (14, 25),
			"Fast": (24, 15),
		}
		speed, delay = speed_map.get(self.speed_var.get(), (14, 25))
		self.animation_speed = speed
		self.animation_delay = delay

	def _on_start(self) -> None:
		try:
			disk_count = int(self.disk_entry_var.get())
		except ValueError:
			messagebox.showerror("Invalid input", "Enter an integer between 1 and 8.")
			return

		if not (1 <= disk_count <= self.max_disks):
			messagebox.showerror("Invalid input", "Enter an integer between 1 and 8.")
			return

		self._cancel_animation()

		mode = self.mode_var.get()
		self.is_manual = mode == "Manual Play"
		self.manual_moves = 0
		self.manual_goal = (2 ** disk_count) - 1
		self.selected_peg = None
		self.current_move = None
		self.moves.clear()
		self.move_index = 0
		self.total_moves = 0
		self.stop_button.config(state=tk.NORMAL)

		if self.is_manual:
			self.start_button.config(state=tk.NORMAL)
		else:
			self.start_button.config(state=tk.DISABLED)
			self.status_var.set("Solving...")

		arrangement_choice = self.arrangement_var.get()
		self._reset_towers(disk_count, arrangement_choice)
		self._setup_scene()

		if self.is_manual:
			self.status_var.set(f"Manual Moves: 0 (Goal: {self.manual_goal})")
			return

		self._apply_speed_selection()
		self.moves.clear()
		if arrangement_choice == "Randomized":
			start_state = self._state_from_towers()
			goal_state = (tuple(), tuple(), tuple(range(disk_count, 0, -1)))
			solution = self._solve_from_state(start_state, goal_state)
			if not solution and start_state != goal_state:
				messagebox.showerror("No Solution", "Unable to compute a legal sequence from the randomized arrangement.")
				self._on_stop()
				return
			self.moves = solution
		else:
			self._solve_hanoi(disk_count, "A", "C", "B")
		self.total_moves = len(self.moves)
		self.status_var.set(f"Moves: 0/{self.total_moves}")
		self._animate_moves()

	def _solve_hanoi(self, n: int, source: str, destination: str, auxiliary: str) -> None:
		if n == 1:
			self.moves.append((source, destination))
			return
		self._solve_hanoi(n - 1, source, auxiliary, destination)
		self.moves.append((source, destination))
		self._solve_hanoi(n - 1, auxiliary, destination, source)

	def _animate_moves(self) -> None:
		self.animation_job = None
		if self.move_index >= len(self.moves):
			self.start_button.config(state=tk.NORMAL)
			self.status_var.set(f"Moves: {self.total_moves}")
			self.stop_button.config(state=tk.DISABLED)
			return

		source, destination = self.moves[self.move_index]
		disk = self.towers[source][-1]

		self.current_move = {
			"disk": disk,
			"source": source,
			"destination": destination,
			"target_center_x": self.peg_positions[destination],
			"target_top": self._level_to_top(len(self.towers[destination])),
		}

		self._animate_current_move_step()

	def _animate_current_move_step(self) -> None:
		self.animation_job = None
		if not self.current_move:
			return

		disk = self.current_move["disk"]
		rect_id, text_id = self.disk_items[disk]
		x1, y1, x2, _ = self.canvas.coords(rect_id)
		center_x = (x1 + x2) / 2

		if "phase" not in self.current_move:
			self.current_move["phase"] = "up"

		phase = self.current_move["phase"]

		if phase == "up":
			remaining = max(0.0, y1 - self.lift_top)
			if remaining <= self.animation_speed:
				dy = -remaining
				self.canvas.move(rect_id, 0, dy)
				self.canvas.move(text_id, 0, dy)
				self.current_move["phase"] = "horizontal"
			else:
				self.canvas.move(rect_id, 0, -self.animation_speed)
				self.canvas.move(text_id, 0, -self.animation_speed)
		elif phase == "horizontal":
			target_x = self.current_move["target_center_x"]
			remaining = target_x - center_x
			step = self.animation_speed if remaining > 0 else -self.animation_speed
			if abs(remaining) <= self.animation_speed:
				dx = remaining
				self.canvas.move(rect_id, dx, 0)
				self.canvas.move(text_id, dx, 0)
				self.current_move["phase"] = "down"
			else:
				self.canvas.move(rect_id, step, 0)
				self.canvas.move(text_id, step, 0)
		elif phase == "down":
			target_top = self.current_move["target_top"]
			remaining = max(0.0, target_top - y1)
			if remaining <= self.animation_speed:
				self.canvas.move(rect_id, 0, remaining)
				self.canvas.move(text_id, 0, remaining)
				self._finalize_move()
				return
			self.canvas.move(rect_id, 0, self.animation_speed)
			self.canvas.move(text_id, 0, self.animation_speed)

		self.animation_job = self.root.after(self.animation_delay, self._animate_current_move_step)

	def _finalize_move(self) -> None:
		if not self.current_move:
			return

		disk = self.current_move["disk"]
		source = self.current_move["source"]
		destination = self.current_move["destination"]

		popped = self.towers[source].pop()
		if popped != disk:
			self.towers[source].append(popped)
			self.current_move = None
			return

		self.towers[destination].append(disk)
		self._position_disk(disk, destination, len(self.towers[destination]) - 1)
		self.move_index += 1
		self.status_var.set(f"Moves: {self.move_index}/{self.total_moves}")
		self.current_move = None
		self.animation_job = self.root.after(200, self._animate_moves)

	def _cancel_animation(self) -> None:
		if self.animation_job is None:
			return
		try:
			self.root.after_cancel(self.animation_job)
		except (tk.TclError, ValueError):
			pass
		self.animation_job = None

	def _on_stop(self) -> None:
		self._cancel_animation()
		self.current_move = None
		self.moves.clear()
		self.move_index = 0
		self.total_moves = 0
		self.selected_peg = None
		self.manual_moves = 0
		if self.is_manual:
			self.manual_goal = (2 ** self.current_disk_count) - 1

		self._reset_towers(self.current_disk_count)
		self._setup_scene()

		self.start_button.config(state=tk.NORMAL)
		self.stop_button.config(state=tk.DISABLED)

		if self.is_manual:
			self.status_var.set(f"Manual Moves: 0 (Goal: {self.manual_goal})")
		else:
			self.status_var.set("Moves: 0")

	def _on_canvas_click(self, event: tk.Event) -> None:
		if not self.is_manual:
			return

		peg = self._closest_peg(event.x)
		if peg not in self.towers:
			return

		if self.selected_peg is None:
			if not self.towers[peg]:
				return
			disk = self.towers[peg][-1]
			self.selected_peg = peg
			self._set_disk_highlight(disk, True)
			self.status_var.set(f"Selected peg {peg}. Manual Moves: {self.manual_moves} (Goal: {self.manual_goal})")
			return

		if peg == self.selected_peg:
			if self.towers[peg]:
				disk = self.towers[peg][-1]
				self._set_disk_highlight(disk, False)
			self.selected_peg = None
			self.status_var.set(f"Manual Moves: {self.manual_moves} (Goal: {self.manual_goal})")
			return

		source = self.selected_peg
		disk = self.towers[source][-1]
		if (not self.allow_larger_on_smaller) and self.towers[peg] and self.towers[peg][-1] < disk:
			self._set_disk_highlight(disk, False)
			self.selected_peg = None
			self.status_var.set(f"Illegal move. Manual Moves: {self.manual_moves} (Goal: {self.manual_goal})")
			self.root.bell()
			return

		self.towers[source].pop()
		self.towers[peg].append(disk)
		self._set_disk_highlight(disk, False)
		self.selected_peg = None
		self._position_disk(disk, peg, len(self.towers[peg]) - 1)
		self.manual_moves += 1

		if len(self.towers["C"]) == self.current_disk_count:
			self.status_var.set(f"Completed in {self.manual_moves} moves! Optimal: {self.manual_goal}.")
			messagebox.showinfo("Congratulations", f"You solved it in {self.manual_moves} moves.")
		else:
			self.status_var.set(f"Manual Moves: {self.manual_moves} (Goal: {self.manual_goal})")

	def _closest_peg(self, x: float) -> str:
		return min(self.peg_positions, key=lambda peg: abs(self.peg_positions[peg] - x))

	def _set_disk_highlight(self, disk_size: int, highlight: bool) -> None:
		item = self.disk_items.get(disk_size)
		if not item:
			return
		rect_id, _ = item
		if highlight:
			self.canvas.itemconfig(rect_id, outline="#ffd43b", width=3)
		else:
			self.canvas.itemconfig(rect_id, outline="#333", width=1)

	def _on_back(self) -> None:
		if self.on_exit:
			self.on_exit()


class Node:
	def __init__(self, val: int) -> None:
		self.val = val
		self.left: Node | None = None
		self.right: Node | None = None
		self.x = 0.0
		self.y = 0.0
		self.highlight = False


class BinaryTree:
	def __init__(self) -> None:
		self.root: Node | None = None
		self.max_depth = 5
		self.node_size = 32

	def insert(self, val: int) -> bool:
		if not self.root:
			self.root = Node(val)
			return True

		queue: list[tuple[Node, int]] = [(self.root, 1)]
		while queue:
			node, depth = queue.pop(0)
			if depth >= self.max_depth:
				return False
			if not node.left:
				node.left = Node(val)
				return True
			if not node.right:
				node.right = Node(val)
				return True
			queue.append((node.left, depth + 1))
			queue.append((node.right, depth + 1))
		return False

	def get_preorder(self) -> tuple[list[int], list[Node]]:
		result: list[int] = []
		nodes: list[Node] = []

		def pre(node: Node | None) -> None:
			if node:
				nodes.append(node)
				result.append(node.val)
				pre(node.left)
				pre(node.right)

		pre(self.root)
		return result, nodes

	def get_inorder(self) -> tuple[list[int], list[Node]]:
		result: list[int] = []
		nodes: list[Node] = []

		def ino(node: Node | None) -> None:
			if node:
				ino(node.left)
				nodes.append(node)
				result.append(node.val)
				ino(node.right)

		ino(self.root)
		return result, nodes

	def get_postorder(self) -> tuple[list[int], list[Node]]:
		result: list[int] = []
		nodes: list[Node] = []

		def post(node: Node | None) -> None:
			if node:
				post(node.left)
				post(node.right)
				nodes.append(node)
				result.append(node.val)

		post(self.root)
		return result, nodes

	def get_levelorder(self) -> tuple[list[int], list[Node]]:
		if not self.root:
			return [], []
		result: list[int] = []
		nodes: list[Node] = []
		queue: list[Node] = [self.root]
		while queue:
			node = queue.pop(0)
			nodes.append(node)
			result.append(node.val)
			if node.left:
				queue.append(node.left)
			if node.right:
				queue.append(node.right)
		return result, nodes


class TreeVisualizer:
	def __init__(self, root: tk.Toplevel, on_exit: Callable[[], None] | None = None) -> None:
		self.root = root
		self.on_exit = on_exit
		self.root.title("🌳 BINARY TREE VISUALIZER")
		self.root.resizable(True, True)
		try:
			self.root.state("zoomed")
		except tk.TclError:
			self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
		self.root.minsize(900, 650)
		self.root.configure(bg="#0a0a1a")
		self.root.protocol("WM_DELETE_WINDOW", self._on_close)

		self.tree = BinaryTree()
		self.animating = False
		self.anim_nodes: list[Node] = []
		self.anim_index = 0
		self._anim_after_id: str | None = None

		self.setup_ui()

	def _on_close(self) -> None:
		self.stop_animation()
		if self.on_exit:
			self.on_exit()
		else:
			self.root.destroy()

	def setup_ui(self) -> None:
		
		header = tk.Frame(self.root, bg="#2E8B57", height=70)
		header.pack(fill=tk.X, pady=5)
		header.grid_columnconfigure(0, weight=1)
		header.grid_columnconfigure(1, weight=0)
		header.grid_columnconfigure(2, weight=1)

		tk.Label(
			header,
			text="🌳 BINARY TREE VISUALIZER",
			font=("Arial", 24, "bold"),
			bg="#2E8B57",
			fg="white",
		).grid(row=0, column=1, pady=15)

		if self.on_exit is not None:
			tk.Button(
				header,
				text="Back to Menu",
				font=("Arial", 12, "bold"),
				bg="#1f6f4a",
				fg="white",
				activebackground="#145c3a",
				activeforeground="white",
				command=self._on_close,
				cursor="hand2",
				relief=tk.RAISED,
				bd=2,
			).grid(row=0, column=2, padx=18, pady=15, sticky="e")

		
		main = tk.Frame(self.root, bg="#0a0a1a")
		main.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

		
		left = tk.Frame(main, bg="#16213e", width=300, relief=tk.RAISED, borderwidth=3)
		left.pack(side=tk.LEFT, fill=tk.Y)
		left.pack_propagate(False)

		
		tk.Label(left, text="CONTROLS", font=("Arial", 20, "bold"), bg="#16213e", fg="white").pack(pady=20)

		
		tk.Label(left, text="NODE VALUE:", bg="#16213e", fg="white", font=("Arial", 12, "bold")).pack(anchor="w", padx=30, pady=(10, 5))

		self.val_entry = tk.Entry(left, font=("Arial", 14, "bold"), bg="white", relief=tk.SOLID, borderwidth=2)
		self.val_entry.pack(fill=tk.X, padx=30, pady=5)

		
		btn_style = {"font": ("Arial", 12, "bold"), "height": 2, "width": 22, "border": 0, "cursor": "hand2", "bd": 3}

		tk.Button(left, text="🚗 INSERT NODE", bg="#4ECDC4", fg="white", command=self.insert_node, **btn_style).pack(pady=10)
		tk.Button(left, text="🎲 RANDOM TREE", bg="#FFD166", fg="black", command=self.random_tree, **btn_style).pack(pady=10)
		tk.Button(left, text="🗑️ CLEAR TREE", bg="#EF476F", fg="white", command=self.clear_tree, **btn_style).pack(pady=10)

	
		tk.Label(left, text="TRAVERSALS", font=("Arial", 20, "bold"), bg="#16213e", fg="white").pack(pady=20)

		colors = ["#2E8B57", "#4682B4", "#8B4513", "#7209B7"]
		texts = ["🔍 PRE-ORDER", "📊 IN-ORDER", "📈 POST-ORDER", "📋 LEVEL-ORDER"]
		commands = [self.show_preorder, self.show_inorder, self.show_postorder, self.show_levelorder]

		for color, text, cmd in zip(colors, texts, commands, strict=False):
			btn = tk.Button(
				left,
				text=text,
				bg=color,
				fg="white",
				font=("Arial", 12, "bold"),
				height=2,
				width=22,
				border=0,
				command=cmd,
				cursor="hand2",
				bd=3,
			)
			btn.pack(pady=8)

		
		tk.Button(
			left,
			text="⏹️ STOP ANIMATION",
			bg="#666666",
			fg="white",
			font=("Arial", 12, "bold"),
			height=2,
			width=22,
			border=0,
			command=self.stop_animation,
			cursor="hand2",
			bd=3,
		).pack(pady=15)

		
		center = tk.Frame(main, bg="#0a0a1a")
		center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

		
		canvas_frame = tk.Frame(center, bg="#4682B4", relief=tk.RAISED, borderwidth=4)
		canvas_frame.pack(fill=tk.BOTH, expand=True)

		self.canvas = tk.Canvas(canvas_frame, bg="#0a0a1a", highlightthickness=0)
		self.canvas.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)

		
		right = tk.Frame(main, bg="#16213e", width=350, relief=tk.RAISED, borderwidth=3)
		right.pack(side=tk.RIGHT, fill=tk.Y)
		right.pack_propagate(False)

		
		tk.Label(right, text="TRAVERSAL RESULTS", font=("Arial", 20, "bold"), bg="#16213e", fg="white").pack(pady=20)

		self.traversal_notebook = tk.Frame(right, bg="#16213e")
		self.traversal_notebook.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

		self.preorder_frame = tk.Frame(self.traversal_notebook, bg="#0f3460")
		self.inorder_frame = tk.Frame(self.traversal_notebook, bg="#0f3460")
		self.postorder_frame = tk.Frame(self.traversal_notebook, bg="#0f3460")
		self.levelorder_frame = tk.Frame(self.traversal_notebook, bg="#0f3460")

		self.preorder_frame.pack(fill=tk.BOTH, expand=True, pady=5)
		self.inorder_frame.pack(fill=tk.BOTH, expand=True, pady=5)
		self.postorder_frame.pack(fill=tk.BOTH, expand=True, pady=5)
		self.levelorder_frame.pack(fill=tk.BOTH, expand=True, pady=5)

		self.preorder_label = tk.Label(self.preorder_frame, text="PRE-ORDER:\n", font=("Arial", 12, "bold"), bg="#0f3460", fg="white", justify=tk.LEFT, wraplength=300)
		self.preorder_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

		self.inorder_label = tk.Label(self.inorder_frame, text="IN-ORDER:\n", font=("Arial", 12, "bold"), bg="#0f3460", fg="white", justify=tk.LEFT, wraplength=300)
		self.inorder_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

		self.postorder_label = tk.Label(self.postorder_frame, text="POST-ORDER:\n", font=("Arial", 12, "bold"), bg="#0f3460", fg="white", justify=tk.LEFT, wraplength=300)
		self.postorder_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

		self.levelorder_label = tk.Label(self.levelorder_frame, text="LEVEL-ORDER:\n", font=("Arial", 12, "bold"), bg="#0f3460", fg="white", justify=tk.LEFT, wraplength=300)
		self.levelorder_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

		self.update_all_traversals()

		self.status = tk.Label(self.root, text="✅ READY - BUILD YOUR TREE!", bg="#2E8B57", fg="white", font=("Arial", 13, "bold"), height=2, anchor="w", padx=20)
		self.status.pack(side=tk.BOTTOM, fill=tk.X)

		self.canvas.bind("<Configure>", lambda _e: self.draw_tree())

	def insert_node(self) -> None:
		if self.animating:
			self.set_status("❌ WAIT FOR ANIMATION TO FINISH", "error")
			return
		try:
			val = int(self.val_entry.get())
			if 0 <= val <= 999 and self.tree.insert(val):
				self.val_entry.delete(0, tk.END)
				self.draw_tree()
				self.update_all_traversals()
				self.set_status(f"✅ INSERTED NODE {val}", "success")
			else:
				self.set_status("❌ INVALID VALUE OR TREE FULL", "error")
		except Exception:
			self.set_status("❌ ENTER A VALID NUMBER", "error")

	def random_tree(self) -> None:
		if self.animating:
			self.set_status("❌ WAIT FOR ANIMATION TO FINISH", "error")
			return
		self.tree.root = None
		for _ in range(random.randint(5, 15)):
			self.tree.insert(random.randint(1, 99))
		self.draw_tree()
		self.update_all_traversals()
		self.set_status("🎲 RANDOM TREE GENERATED!", "success")

	def clear_tree(self) -> None:
		if self.animating:
			self.set_status("❌ WAIT FOR ANIMATION TO FINISH", "error")
			return
		self.tree.root = None
		self.draw_tree()
		self.update_all_traversals()
		self.set_status("🗑️ TREE CLEARED", "info")

	def calculate_positions(self) -> None:
		def assign(node: Node | None, depth: int, left: float, right: float) -> None:
			if not node:
				return
			node.x = (left + right) / 2
			node.y = 100 + depth * 120
			assign(node.left, depth + 1, left, node.x)
			assign(node.right, depth + 1, node.x, right)

		if self.tree.root:
			width = max(200, self.canvas.winfo_width())
			assign(self.tree.root, 0, 50, width - 50)

	def draw_tree(self) -> None:
		self.canvas.delete("all")
		if not self.tree.root:
			w, h = self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2
			self.canvas.create_text(w, h, text="🌳", font=("Arial", 80, "bold"), fill="#4ECDC4")
			self.canvas.create_text(w, h + 80, text="TREE IS EMPTY", font=("Arial", 20, "bold"), fill="white")
			self.canvas.create_text(w, h + 120, text="ADD SOME NODES!", font=("Arial", 16, "bold"), fill="#FFD166")
			return

		self.calculate_positions()
		self._draw_connections(self.tree.root)
		self._draw_nodes(self.tree.root)

	def _draw_connections(self, node: Node | None) -> None:
		if not node:
			return
		line_color = "#FF9900" if node.highlight else "#45B7AF"
		line_width = 5 if node.highlight else 3

		for child in (node.left, node.right):
			if child:
				self.canvas.create_line(node.x, node.y, child.x, child.y, fill=line_color, width=line_width)
				self._draw_connections(child)

	def _draw_nodes(self, node: Node | None) -> None:
		if not node:
			return

		if node.highlight:
			color = "#FF3366"
			size = self.tree.node_size + 10
			outline_width = 4
		elif node == self.tree.root:
			color = "#00CED1"
			size = self.tree.node_size + 8
			outline_width = 4
		else:
			color = "#4ECDC4"
			size = self.tree.node_size
			outline_width = 3

		shadow_offset = 4
		self.canvas.create_oval(
			node.x - size + shadow_offset,
			node.y - size + shadow_offset,
			node.x + size + shadow_offset,
			node.y + size + shadow_offset,
			fill="black",
			outline="black",
			width=0,
		)
		self.canvas.create_oval(node.x - size, node.y - size, node.x + size, node.y + size, fill=color, outline="white", width=outline_width)
		self.canvas.create_text(node.x + 2, node.y + 2, text=str(node.val), font=("Arial", 14, "bold"), fill="black")
		self.canvas.create_text(node.x, node.y, text=str(node.val), font=("Arial", 14, "bold"), fill="white")

		self._draw_nodes(node.left)
		self._draw_nodes(node.right)

	def update_all_traversals(self) -> None:
		preorder_result, _ = self.tree.get_preorder()
		preorder_text = "PRE-ORDER:\n\n"
		if preorder_result:
			preorder_text += " → ".join(map(str, preorder_result))
			preorder_text += f"\n\nTotal: {len(preorder_result)} nodes"
		else:
			preorder_text += "Tree is empty"
		self.preorder_label.config(text=preorder_text)

		inorder_result, _ = self.tree.get_inorder()
		inorder_text = "IN-ORDER:\n\n"
		if inorder_result:
			inorder_text += " → ".join(map(str, inorder_result))
			inorder_text += f"\n\nTotal: {len(inorder_result)} nodes"
		else:
			inorder_text += "Tree is empty"
		self.inorder_label.config(text=inorder_text)

		postorder_result, _ = self.tree.get_postorder()
		postorder_text = "POST-ORDER:\n\n"
		if postorder_result:
			postorder_text += " → ".join(map(str, postorder_result))
			postorder_text += f"\n\nTotal: {len(postorder_result)} nodes"
		else:
			postorder_text += "Tree is empty"
		self.postorder_label.config(text=postorder_text)

		levelorder_result, _ = self.tree.get_levelorder()
		levelorder_text = "LEVEL-ORDER:\n\n"
		if levelorder_result:
			levelorder_text += " → ".join(map(str, levelorder_result))
			levelorder_text += f"\n\nTotal: {len(levelorder_result)} nodes"
		else:
			levelorder_text += "Tree is empty"
		self.levelorder_label.config(text=levelorder_text)

	def show_traversal(self, traversal_func: Callable[[], tuple[list[int], list[Node]]], name: str) -> None:
		if self.animating:
			self.set_status("❌ ANIMATION IN PROGRESS", "error")
			return
		if not self.tree.root:
			self.set_status("❌ TREE IS EMPTY", "error")
			return

		self.animating = True
		_result, nodes = traversal_func()
		self.anim_nodes = nodes
		self.anim_index = 0

		self.highlight_traversal_label(name)
		self.set_status(f"🔄 ANIMATING {name.upper()} TRAVERSAL...", "info")
		self._animate_next_node(nodes, name)

	def highlight_traversal_label(self, name: str) -> None:
		labels = {
			"PRE-ORDER": self.preorder_label,
			"IN-ORDER": self.inorder_label,
			"POST-ORDER": self.postorder_label,
			"LEVEL-ORDER": self.levelorder_label,
		}
		for label_name, label in labels.items():
			if label_name == name:
				label.config(bg="#FF9900", fg="black", font=("Arial", 12, "bold"))
			else:
				label.config(bg="#0f3460", fg="white", font=("Arial", 12, "bold"))

	def _animate_next_node(self, nodes: list[Node], name: str) -> None:
		if not self.animating:
			return
		if self.anim_index < len(nodes):
			if self.anim_index > 0:
				nodes[self.anim_index - 1].highlight = False

			current = nodes[self.anim_index]
			current.highlight = True
			self.draw_tree()
			self.anim_index += 1

			self._anim_after_id = self.root.after(400, lambda: self._animate_next_node(nodes, name))
			return

		if nodes:
			nodes[-1].highlight = False
		self.animating = False
		self.anim_index = 0
		self.draw_tree()
		self._anim_after_id = self.root.after(1000, self.reset_label_highlighting)
		self.set_status(f"✅ {name.upper()} TRAVERSAL COMPLETE!", "success")

	def reset_label_highlighting(self) -> None:
		self.preorder_label.config(bg="#0f3460", fg="white")
		self.inorder_label.config(bg="#0f3460", fg="white")
		self.postorder_label.config(bg="#0f3460", fg="white")
		self.levelorder_label.config(bg="#0f3460", fg="white")

	def show_preorder(self) -> None:
		self.show_traversal(self.tree.get_preorder, "PRE-ORDER")

	def show_inorder(self) -> None:
		self.show_traversal(self.tree.get_inorder, "IN-ORDER")

	def show_postorder(self) -> None:
		self.show_traversal(self.tree.get_postorder, "POST-ORDER")

	def show_levelorder(self) -> None:
		self.show_traversal(self.tree.get_levelorder, "LEVEL-ORDER")

	def stop_animation(self) -> None:
		if self._anim_after_id is not None:
			try:
				self.root.after_cancel(self._anim_after_id)
			except (tk.TclError, ValueError):
				pass
			self._anim_after_id = None
		if self.animating:
			self.animating = False
		for node in self.anim_nodes:
			node.highlight = False
		self.anim_nodes = []
		self.anim_index = 0
		self.draw_tree()
		self.reset_label_highlighting()
		self.set_status("⏹️ ANIMATION STOPPED", "info")

	def set_status(self, msg: str, type: str = "info") -> None:
		colors = {"info": "#2E8B57", "success": "#2E8B57", "error": "#EF476F", "warning": "#FF9900"}
		self.status.config(text=msg, bg=colors.get(type, "#2E8B57"))


class BSTNode:
	def __init__(self, value: int, x: float, y: float) -> None:
		self.value = value
		self.left: BSTNode | None = None
		self.right: BSTNode | None = None
		self.x = x
		self.y = y
		self.oval: int | None = None
		self.text: int | None = None
		self.color: str = "#4ECDC4"


class BinarySearchTree:
	def __init__(self, canvas: tk.Canvas, ui_root: tk.Misc) -> None:
		self.root: BSTNode | None = None
		self.canvas = canvas
		self.ui_root = ui_root
		self._colors = ["#ff6f61", "#6b5b95", "#88b04b", "#f7cac9", "#92a8d1"]

	def insert_animated(self, value: int, on_done: Callable[[], None] | None = None) -> None:
		w = max(1, int(self.canvas.winfo_width() or 0))
		root_x = w / 2
		root_y = 70
		if self.root is None:
			self.root = BSTNode(value, root_x, root_y)
			self.draw_node(self.root)
			if on_done:
				self.ui_root.after(450, on_done)
			return

		start_offset = max(60, w // 4)
		self._insert_step(self.root, value, self.root.x, self.root.y, start_offset, on_done)

	def _insert_step(
		self,
		current: BSTNode,
		value: int,
		x: float,
		y: float,
		offset: int,
		on_done: Callable[[], None] | None,
	) -> None:
		def after_highlight() -> None:
			if value < current.value:
				if current.left is None:
					child = BSTNode(value, x - offset, y + 90)
					current.left = child
					self.draw_line(current, child)
					self.draw_node(child)
					if on_done:
						self.ui_root.after(450, on_done)
					return
				self._insert_step(current.left, value, x - offset, y + 90, max(35, offset // 2), on_done)
				return

			
			if current.right is None:
				child = BSTNode(value, x + offset, y + 90)
				current.right = child
				self.draw_line(current, child)
				self.draw_node(child)
				if on_done:
					self.ui_root.after(450, on_done)
				return
			self._insert_step(current.right, value, x + offset, y + 90, max(35, offset // 2), on_done)

		self.highlight_node(current, after_highlight)

	def draw_node(self, node: BSTNode) -> None:
		r = 20
		node.color = random.choice(self._colors)
		node.oval = self.canvas.create_oval(
			node.x - r,
			node.y - r,
			node.x + r,
			node.y + r,
			fill=node.color,
			outline="#ffffff",
			width=2,
		)
		node.text = self.canvas.create_text(node.x, node.y, text=str(node.value), fill="#ffffff")
		self.canvas.update_idletasks()

	def draw_line(self, parent: BSTNode, child: BSTNode) -> None:
		self.canvas.create_line(
			parent.x,
			parent.y + 20,
			child.x,
			child.y - 20,
			fill="#ffffff",
			width=2,
		)
		self.canvas.update_idletasks()

	def highlight_node(self, node: BSTNode, after: Callable[[], None] | None = None) -> None:
		if node.oval is None:
			if after:
				after()
			return
		self.canvas.itemconfig(node.oval, fill="#ffeb3b")
		self.canvas.update_idletasks()

		def revert_and_continue() -> None:
			if node.oval is not None:
				self.canvas.itemconfig(node.oval, fill=node.color)
				self.canvas.update_idletasks()
			if after:
				after()

		self.ui_root.after(300, revert_and_continue)


class BSTApp:
	def __init__(self, root: tk.Toplevel | tk.Tk, on_exit: Callable[[], None] | None = None) -> None:
		self.root = root
		self.on_exit = on_exit
		self.root.title("BST Insertion Simulation")
		self.root.configure(bg="#1a1a1a")
		self.root.resizable(True, True)
		try:
			self.root.state("zoomed")
		except tk.TclError:
			self.root.geometry("1000x720")

		self.numbers: list[int] = []
		self._inserting = False
		self._insert_index = 0

		
		header = tk.Frame(self.root, bg="#1a1a1a")
		header.pack(fill=tk.X, padx=12, pady=(12, 6))
		tk.Label(header, text="BST Insertion Simulation", bg="#1a1a1a", fg="#ffffff", font=("Arial", 16, "bold")).pack(side=tk.LEFT)
		if self.on_exit is not None:
			ttk.Button(header, text="Back to Menu", command=self._on_back).pack(side=tk.RIGHT)

		self.canvas = tk.Canvas(self.root, width=900, height=620, bg="#121212", highlightthickness=0)
		self.canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

		controls = tk.Frame(self.root, bg="#1a1a1a")
		controls.pack(fill=tk.X, padx=12, pady=(0, 12))

		self.entry = tk.Entry(
			controls,
			bg="#1e1e1e",
			fg="#ffffff",
			insertbackground="#ffffff",
			relief="flat",
			width=30,
		)
		self.entry.pack(side=tk.LEFT, padx=(0, 10))
		self.entry.bind("<Return>", self.enter_key_add)

		self.add_btn = tk.Button(
			controls,
			text="Add Number",
			command=self.add_number,
			bg="#3f51b5",
			fg="#ffffff",
			activebackground="#5c6bc0",
			relief="flat",
			width=16,
		)
		self.add_btn.pack(side=tk.LEFT, padx=(0, 10))

		self.start_btn = tk.Button(
			controls,
			text="Start BST Simulation",
			command=self.start_simulation,
			bg="#009688",
			fg="#ffffff",
			activebackground="#26a69a",
			relief="flat",
			width=20,
		)
		self.start_btn.pack(side=tk.LEFT)

		info = tk.Frame(self.root, bg="#1a1a1a")
		info.pack(fill=tk.X, padx=12, pady=(0, 12))
		self.counter_label = tk.Label(info, text="Numbers added: 0", bg="#1a1a1a", fg="#bfbfbf", font=("Arial", 10))
		self.counter_label.pack(anchor="w")
		self.list_label = tk.Label(info, text="Entered numbers: []", bg="#1a1a1a", fg="#bfbfbf", font=("Arial", 10))
		self.list_label.pack(anchor="w")

		self.bst = BinarySearchTree(self.canvas, self.root)

	def _on_back(self) -> None:
		if self._inserting:
			messagebox.showinfo("Please wait", "Simulation is running. Let it finish, then go back to menu.")
			return
		if self.on_exit is not None:
			self.on_exit()

	def enter_key_add(self, _event: tk.Event) -> None:
		self.add_number()

	def add_number(self) -> None:
		if self._inserting:
			return
		if len(self.numbers) >= 30:
			messagebox.showwarning("Limit Reached", "Maximum of 30 numbers only.")
			return
		try:
			num = int(self.entry.get())
			self.numbers.append(num)
			self.entry.delete(0, tk.END)
			self.counter_label.config(text=f"Numbers added: {len(self.numbers)}")
			self.list_label.config(text=f"Entered numbers: {self.numbers}")
		except ValueError:
			messagebox.showerror("Error", "Please enter a valid integer.")

	def start_simulation(self) -> None:
		if self._inserting:
			return
		if len(self.numbers) < 10:
			messagebox.showwarning("Not Enough", "Please enter at least 10 numbers.")
			return
		self.canvas.delete("all")
		self.bst = BinarySearchTree(self.canvas, self.root)
		self._inserting = True
		self._insert_index = 0
		self.add_btn.config(state=tk.DISABLED)
		self.start_btn.config(state=tk.DISABLED)
		self.entry.config(state=tk.DISABLED)
		self._insert_next()

	def _insert_next(self) -> None:
		if self._insert_index >= len(self.numbers):
			self._inserting = False
			self.add_btn.config(state=tk.NORMAL)
			self.start_btn.config(state=tk.NORMAL)
			self.entry.config(state=tk.NORMAL)
			return
		num = self.numbers[self._insert_index]
		self._insert_index += 1
		self.bst.insert_animated(num, on_done=self._insert_next)



class ParkingGarageApp:
	def __init__(self, root: tk.Toplevel | tk.Tk, on_exit: Callable[[], None] | None = None) -> None:
		self.root = root
		self.root.title("Garage Parking System")
		self.root.configure(bg="#2c3e50")
		self.root.resizable(True, True)
		try:
			self.root.state("zoomed")
		except tk.TclError:
			self.root.geometry("1200x750")
		self.on_exit = on_exit

		
		self.entry_queue = deque()  # Queue for vehicles waiting to enter
		self.garage_stack = []  # Stack for parked vehicles
		self.waiting_area = []  # Temporary waiting area during removal
		self.garage_capacity = 10  # Maximum vehicles in garage

		
		self.vehicle_types = {
			"Car": {"color": "#3498db", "symbol": "🚗"},
			"Motorcycle": {"color": "#e74c3c", "symbol": "🏍️"},
			"Truck": {"color": "#f39c12", "symbol": "🚚"},
			"Van": {"color": "#9b59b6", "symbol": "🚐"},
		}

		self.vehicle_count = 0
		self.selected_vehicle_id = None

		self.setup_gui()
		self.initialize_vehicles()
		self.update_display()

	def setup_gui(self) -> None:
		
		main_frame = tk.Frame(self.root, bg="#2c3e50")
		main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

		
		title_row = tk.Frame(main_frame, bg="#2c3e50")
		title_row.pack(fill=tk.X, pady=10)
		tk.Label(
			title_row,
			text="🚗 Garage Parking System 🚗",
			font=("Arial", 20, "bold"),
			bg="#2c3e50",
			fg="white",
		).pack(side=tk.LEFT)
		if self.on_exit is not None:
			ttk.Button(title_row, text="Back to Menu", command=self.on_exit).pack(side=tk.RIGHT, padx=10)

		
		content_frame = tk.Frame(main_frame, bg="#2c3e50")
		content_frame.pack(fill=tk.BOTH, expand=True)

		
		garage_frame = tk.Frame(content_frame, bg="#34495e", relief=tk.RAISED, bd=2)
		garage_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
		tk.Label(
			garage_frame,
			text="GARAGE (Stack - LIFO)",
			font=("Arial", 14, "bold"),
			bg="#34495e",
			fg="#3498db",
		).pack(pady=10)
		self.garage_canvas = tk.Canvas(garage_frame, bg="#2c3e50", highlightthickness=0)
		self.garage_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

		
		control_frame = tk.Frame(content_frame, bg="#34495e", relief=tk.RAISED, bd=2)
		control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5)
		tk.Label(control_frame, text="CONTROLS", font=("Arial", 14, "bold"), bg="#34495e", fg="#2ecc71").pack(pady=10)

		
		tk.Label(control_frame, text="Vehicle Type:", font=("Arial", 11), bg="#34495e", fg="white").pack(pady=5)
		self.selected_vehicle = tk.StringVar(value="Car")
		for vehicle in self.vehicle_types.keys():
			rb = tk.Radiobutton(
				control_frame,
				text=vehicle,
				variable=self.selected_vehicle,
				value=vehicle,
				bg="#34495e",
				fg="white",
				selectcolor="#2c3e50",
			)
			rb.pack(pady=2)

		
		button_frame = tk.Frame(control_frame, bg="#34495e")
		button_frame.pack(pady=10)
		buttons = [
			("🚗 Add to Queue", self.add_to_queue, "#3498db"),
			("🅿️ Park Vehicle", self.park_vehicle, "#2ecc71"),
			("🚪 Remove Selected", self.remove_selected_vehicle, "#e74c3c"),
			("⏏️ Remove Last", self.remove_last_vehicle, "#9b59b6"),
			("🔄 Process Queue", self.process_queue, "#f39c12"),
			("🧹 Clear All", self.clear_all, "#95a5a6"),
		]
		for text, command, color in buttons:
			btn = tk.Button(button_frame, text=text, command=command, bg=color, fg="white", font=("Arial", 10), width=15, height=1)
			btn.pack(pady=5)

		
		tk.Label(control_frame, text="Select Vehicle to Remove:", font=("Arial", 10), bg="#34495e", fg="white").pack(pady=5)
		self.vehicle_var = tk.StringVar()
		self.vehicle_dropdown = ttk.Combobox(control_frame, textvariable=self.vehicle_var, font=("Arial", 9), state="readonly", width=15)
		self.vehicle_dropdown.pack(pady=5)
		self.vehicle_dropdown.bind("<<ComboboxSelected>>", self.select_vehicle_for_removal)

		
		status_frame = tk.Frame(control_frame, bg="#2c3e50", relief=tk.SUNKEN, bd=1)
		status_frame.pack(pady=10, fill=tk.X, padx=5)
		self.status_label = tk.Label(status_frame, text="System Ready", font=("Arial", 9), bg="#2c3e50", fg="white", height=3)
		self.status_label.pack(pady=5)

		
		queue_frame = tk.Frame(content_frame, bg="#34495e", relief=tk.RAISED, bd=2)
		queue_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
		tk.Label(queue_frame, text="QUEUE & WAITING AREA", font=("Arial", 14, "bold"), bg="#34495e", fg="#f39c12").pack(pady=10)
		self.queue_canvas = tk.Canvas(queue_frame, bg="#2c3e50", highlightthickness=0)
		self.queue_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

		
		stats_frame = tk.Frame(main_frame, bg="#2c3e50")
		stats_frame.pack(fill=tk.X, pady=10)

		
		queue_stats = tk.Frame(stats_frame, bg="#34495e", relief=tk.SUNKEN, bd=1)
		queue_stats.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
		tk.Label(queue_stats, text="Queue: 0", font=("Arial", 11), bg="#2c3e50", fg="white").pack(pady=5)
		self.queue_label = tk.Label(queue_stats, text="Empty", font=("Arial", 9), bg="#2c3e50", fg="white", height=2)
		self.queue_label.pack(pady=5)

		
		garage_stats = tk.Frame(stats_frame, bg="#34495e", relief=tk.SUNKEN, bd=1)
		garage_stats.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
		tk.Label(garage_stats, text="Garage: 0/10", font=("Arial", 11), bg="#2c3e50", fg="white").pack(pady=5)
		self.garage_label = tk.Label(garage_stats, text="Empty", font=("Arial", 9), bg="#2c3e50", fg="white", height=2)
		self.garage_label.pack(pady=5)

		
		waiting_stats = tk.Frame(stats_frame, bg="#34495e", relief=tk.SUNKEN, bd=1)
		waiting_stats.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
		tk.Label(waiting_stats, text="Waiting: 0", font=("Arial", 11), bg="#2c3e50", fg="white").pack(pady=5)
		self.waiting_label = tk.Label(waiting_stats, text="Empty", font=("Arial", 9), bg="#2c3e50", fg="white", height=2)
		self.waiting_label.pack(pady=5)

	def generate_vehicle_id(self, vehicle_type: str) -> str:
		self.vehicle_count += 1
		return f"{vehicle_type[:2]}-{self.vehicle_count:03d}"

	def add_to_queue(self, vehicle_type: str | None = None) -> None:
		if vehicle_type is None:
			vehicle_type = self.selected_vehicle.get()
		if len(self.entry_queue) >= 20:
			self.update_status("Queue full! Cannot add more vehicles.")
			return
		vehicle_id = self.generate_vehicle_id(vehicle_type)
		vehicle_info = {
			"id": vehicle_id,
			"type": vehicle_type,
			"symbol": self.vehicle_types[vehicle_type]["symbol"],
			"color": self.vehicle_types[vehicle_type]["color"],
		}
		self.entry_queue.append(vehicle_info)
		self.update_status(f"Added {vehicle_id} to queue")
		self.update_display()

	def park_vehicle(self) -> None:
		if not self.entry_queue:
			self.update_status("Queue is empty!")
			return
		if len(self.garage_stack) >= self.garage_capacity:
			self.update_status("Garage is full!")
			return
		vehicle = self.entry_queue.popleft()
		self.garage_stack.append(vehicle)
		self.update_status(f"Parked {vehicle['id']}")
		self.update_display()

	def remove_last_vehicle(self) -> None:
		if not self.garage_stack:
			self.update_status("Garage is empty!")
			return
		vehicle = self.garage_stack.pop()
		self.update_status(f"Removed last vehicle: {vehicle['id']}")
		self.update_display()

	def select_vehicle_for_removal(self, _event: tk.Event | None = None) -> None:
		self.selected_vehicle_id = self.vehicle_var.get()
		if self.selected_vehicle_id:
			self.update_status(f"Selected: {self.selected_vehicle_id}")
			self.update_display()

	def remove_selected_vehicle(self) -> None:
		if not self.selected_vehicle_id:
			self.update_status("Select a vehicle first!")
			return
		selected_index = -1
		for i, vehicle in enumerate(self.garage_stack):
			if vehicle["id"] == self.selected_vehicle_id:
				selected_index = i
				break
		if selected_index == -1:
			self.update_status("Vehicle not found!")
			return
		self.update_status(f"Moving vehicles in front of {self.selected_vehicle_id} to waiting area...")
		self.waiting_area = self.garage_stack[selected_index + 1 :]
		self.garage_stack = self.garage_stack[: selected_index + 1]
		self.update_display()
		self.root.update()
		self.root.after(1000)
		removed = self.garage_stack.pop()
		self.update_status(f"Removed {removed['id']}")
		self.update_display()
		self.root.update()
		self.root.after(1000)
		if self.waiting_area:
			self.update_status("Returning vehicles from waiting area to garage...")
			for vehicle in reversed(self.waiting_area):
				if len(self.garage_stack) < self.garage_capacity:
					self.garage_stack.append(vehicle)
				else:
					self.entry_queue.appendleft(vehicle)
			self.waiting_area = []
		self.selected_vehicle_id = None
		self.vehicle_var.set("")
		self.update_status(f"Successfully removed {removed['id']}")
		self.update_display()

	def process_queue(self) -> None:
		if not self.entry_queue:
			self.update_status("Queue is empty!")
			return
		count = 0
		while self.entry_queue and len(self.garage_stack) < self.garage_capacity:
			self.park_vehicle()
			count += 1
		if count > 0:
			self.update_status(f"Processed {count} vehicles")
		else:
			self.update_status("Garage is full!")

	def clear_all(self) -> None:
		self.entry_queue.clear()
		self.garage_stack.clear()
		self.waiting_area.clear()
		self.selected_vehicle_id = None
		self.vehicle_var.set("")
		self.update_status("System cleared")
		self.update_display()

	def update_status(self, message: str) -> None:
		self.status_label.config(text=message)

	def update_display(self) -> None:
		self.queue_label.config(text=f"{len(self.entry_queue)} vehicles")
		self.garage_label.config(text=f"{len(self.garage_stack)}/{self.garage_capacity}")
		self.waiting_label.config(text=f"{len(self.waiting_area)} vehicles")
		vehicle_ids = [v["id"] for v in self.garage_stack]
		self.vehicle_dropdown["values"] = vehicle_ids
		self.draw_garage()
		self.draw_queue()

	def draw_garage(self) -> None:
		self.garage_canvas.delete("all")
		canvas_width = self.garage_canvas.winfo_width()
		canvas_height = self.garage_canvas.winfo_height()
		self.garage_canvas.create_text(
			canvas_width // 2,
			20,
			text=f"GARAGE ({len(self.garage_stack)}/{self.garage_capacity})",
			fill="white",
			font=("Arial", 12, "bold"),
		)
		if not self.garage_stack:
			self.garage_canvas.create_text(canvas_width // 2, canvas_height // 2, text="Empty", fill="gray", font=("Arial", 14, "italic"))
			return
		garage_x = canvas_width // 2
		start_y = 50
		vehicle_height = 60
		for i, vehicle in enumerate(reversed(self.garage_stack)):
			y = start_y + i * vehicle_height
			if y > canvas_height - 50:
				self.garage_canvas.create_text(garage_x, y, text="...", fill="white", font=("Arial", 12))
				break
			outline = "#ff9a3c" if vehicle["id"] == self.selected_vehicle_id else "white"
			width = 3 if vehicle["id"] == self.selected_vehicle_id else 1
			self.garage_canvas.create_rectangle(garage_x - 50, y, garage_x + 50, y + 50, fill=vehicle["color"], outline=outline, width=width)
			self.garage_canvas.create_text(garage_x, y + 20, text=vehicle["symbol"], fill="white", font=("Arial", 14))
			self.garage_canvas.create_text(garage_x, y + 40, text=vehicle["id"], fill="white", font=("Arial", 8))
			if i == 0:
				self.garage_canvas.create_text(garage_x + 60, y + 25, text="TOP", fill="#f39c12", font=("Arial", 9, "bold"))

	def draw_queue(self) -> None:
		self.queue_canvas.delete("all")
		canvas_width = self.queue_canvas.winfo_width()
		canvas_height = self.queue_canvas.winfo_height()
		queue_y = 30
		self.queue_canvas.create_text(canvas_width // 2, queue_y, text="ENTRY QUEUE (FIFO)", fill="#2ecc71", font=("Arial", 12, "bold"))
		if self.entry_queue:
			start_x = 30
			max_visible = min(6, len(self.entry_queue))
			for i, vehicle in enumerate(list(self.entry_queue)[:max_visible]):
				x = start_x + i * 80
				y = queue_y + 30
				self.queue_canvas.create_rectangle(x, y, x + 70, y + 50, fill=vehicle["color"], outline="white")
				self.queue_canvas.create_text(x + 35, y + 20, text=vehicle["symbol"], fill="white", font=("Arial", 12))
				self.queue_canvas.create_text(x + 35, y + 40, text=vehicle["id"][:6], fill="white", font=("Arial", 8))
				if i == 0:
					self.queue_canvas.create_text(x + 35, y - 10, text="FRONT", fill="#2ecc71", font=("Arial", 9, "bold"))
			if len(self.entry_queue) > max_visible:
				self.queue_canvas.create_text(canvas_width // 2, queue_y + 100, text=f"... and {len(self.entry_queue) - max_visible} more", fill="gray", font=("Arial", 9))
		else:
			self.queue_canvas.create_text(canvas_width // 2, queue_y + 60, text="Empty", fill="gray", font=("Arial", 10, "italic"))
		arrow_y = queue_y + 130
		self.queue_canvas.create_line(50, arrow_y, canvas_width - 50, arrow_y, arrow=tk.LAST, fill="#00adb5", width=3)
		self.queue_canvas.create_text(canvas_width // 2, arrow_y - 10, text="Parking Flow →", fill="#00adb5", font=("Arial", 10, "bold"))
		waiting_y = arrow_y + 40
		self.queue_canvas.create_text(canvas_width // 2, waiting_y, text="WAITING AREA (Temporary)", fill="#f39c12", font=("Arial", 12, "bold"))
		if self.waiting_area:
			max_visible_waiting = min(4, len(self.waiting_area))
			start_x = max(30, (canvas_width - max_visible_waiting * 80) // 2)
			for i, vehicle in enumerate(self.waiting_area[:max_visible_waiting]):
				x = start_x + i * 80
				y = waiting_y + 30
				self.queue_canvas.create_rectangle(x, y, x + 70, y + 50, fill=vehicle["color"], outline="white")
				self.queue_canvas.create_text(x + 35, y + 20, text=vehicle["symbol"], fill="white", font=("Arial", 12))
				self.queue_canvas.create_text(x + 35, y + 40, text=vehicle["id"][:6], fill="white", font=("Arial", 8))
			if len(self.waiting_area) > max_visible_waiting:
				self.queue_canvas.create_text(canvas_width // 2, waiting_y + 100, text=f"... and {len(self.waiting_area) - max_visible_waiting} more", fill="gray", font=("Arial", 9))
		else:
			self.queue_canvas.create_rectangle(
				canvas_width // 2 - 100,
				waiting_y + 20,
				canvas_width // 2 + 100,
				waiting_y + 70,
				fill="#0f3460",
				outline="#f39c12",
				width=2,
				dash=(5, 5),
			)
			self.queue_canvas.create_text(canvas_width // 2, waiting_y + 45, text="Empty", fill="#f39c12", font=("Arial", 10, "italic"))

	def initialize_vehicles(self) -> None:
		for _ in range(3):
			vehicle_type = random.choice(list(self.vehicle_types.keys()))
			self.add_to_queue(vehicle_type)
		for _ in range(4):
			if self.entry_queue and len(self.garage_stack) < self.garage_capacity:
				self.park_vehicle()


class MenuApp:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("Algorithm Labyrinth")
		self.root.resizable(True, True)
		try:
			self.root.state("zoomed")
		except tk.TclError:
			self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
		self.root.minsize(520, 340)
		self.game_window: tk.Toplevel | None = None
		self.devs_window: tk.Toplevel | None = None
		self._music_ready = False
		self._music_path: Path | None = None
		self._game_music_path: Path | None = None
		self._menu_music_path: Path | None = None
		self._volume_var = tk.DoubleVar(value=25.0)
		self._dev_photo_images: list[ImageTk.PhotoImage] = []
		self._menu_bg_source = Image.open("dev-picture/bg.jpg").convert("RGB")
		self._menu_bg_tk: ImageTk.PhotoImage | None = None
		self._menu_bg_item: int | None = None
		self.games: dict[str, Callable[[], None] | None] = {
			"Parking Garage (Stacks & Queues)": self._launch_parking_garage,
			"Binary Tree Visualizer": self._launch_binary_tree,
			"Binary Search Tree Simulator": self._launch_bst,
			"Tower of Hanoi": self._launch_hanoi,
		}
		self.game_var = tk.StringVar(value="Tower of Hanoi")

		self.root.protocol("WM_DELETE_WINDOW", self._on_menu_close)

		self._menu_bg_canvas = tk.Canvas(self.root, highlightthickness=0)
		self._menu_bg_canvas.pack(fill=tk.BOTH, expand=True)
		self._menu_bg_canvas.bind("<Configure>", self._on_menu_bg_resize)

		container = ttk.Frame(self._menu_bg_canvas, padding=30)
		container.configure(width=560, height=380)
		container.pack_propagate(False)
		container.place(relx=0.5, rely=0.5, anchor="center")

		title = ttk.Label(container, text="Algorithm Labyrinth", font=("Segoe UI", 18, "bold"))
		title.pack(pady=(0, 20))

		selection_frame = ttk.Frame(container)
		selection_frame.pack(fill=tk.X, pady=5)

		ttk.Label(selection_frame, text="Choose a game:").pack(anchor=tk.W)
		combobox = ttk.Combobox(selection_frame, textvariable=self.game_var, values=list(self.games.keys()), state="readonly")
		combobox.pack(fill=tk.X, pady=(3, 10))
		combobox.current(0)
		combobox.bind("<Return>", lambda _event: self._start_game())
		combobox.bind("<Double-Button-1>", lambda _event: self._start_game())

		start_button = ttk.Button(container, text="Start Selected Game", command=self._start_game, padding=(10, 8))
		start_button.pack(fill=tk.X, pady=6)

		instructions_button = ttk.Button(container, text="How to Play", command=self._show_instructions, padding=(10, 8))
		instructions_button.pack(fill=tk.X, pady=6)

		meet_devs_button = ttk.Button(container, text="Meet the Devs", command=self._show_devs, padding=(10, 8))
		meet_devs_button.pack(fill=tk.X, pady=6)

		quit_button = ttk.Button(container, text="Quit", command=self._on_menu_close, padding=(10, 8))
		quit_button.pack(fill=tk.X, pady=6)

		
		self._audio_box = ttk.Labelframe(self.root, text="Audio", padding=(10, 8))
		self._audio_box.place(x=18, rely=0.96, anchor="sw")

		volume_row = ttk.Frame(self._audio_box)
		volume_row.pack(fill=tk.X)

		self._volume_icon_label = ttk.Label(volume_row, text="🔊")
		self._volume_icon_label.grid(row=0, column=0, sticky="w")

		self._volume_scale = ttk.Scale(
			volume_row,
			from_=0,
			to=100,
			orient=tk.HORIZONTAL,
			variable=self._volume_var,
			command=self._on_volume_change,
		)
		
		try:
			self._volume_scale.configure(length=180)
		except tk.TclError:
			pass
		self._volume_scale.grid(row=0, column=1, sticky="ew", padx=(10, 0))
		volume_row.columnconfigure(1, weight=1)
		self._audio_box.lift()

		self._init_menu_music()
		self._start_menu_music()

	def _init_menu_music(self) -> None:
		"""Initialize menu background music (only for menu/dev screens)."""
		if pygame is None:
			self._music_ready = False
			if hasattr(self, "_volume_scale"):
				self._volume_scale.configure(state=tk.DISABLED)
			return

		base = Path(__file__).resolve().parent / "music-box"
		self._menu_music_path = base / "Dumb Ways to Die Soundtrack_ Main Theme.mp3"
		try:
			pygame.mixer.init()
			self._music_ready = True
			
			self._apply_menu_volume()
			if hasattr(self, "_volume_scale"):
				self._volume_scale.configure(state=tk.NORMAL)
		except Exception:
			self._music_ready = False
			if hasattr(self, "_volume_scale"):
				self._volume_scale.configure(state=tk.DISABLED)

	def _apply_menu_volume(self) -> None:
		if pygame is None:
			return
		try:
			volume = float(self._volume_var.get()) / 100.0
			volume = max(0.0, min(1.0, volume))
			pygame.mixer.music.set_volume(volume)
		except Exception:
			pass

	def _on_volume_change(self, _value: str) -> None:
		if not self._music_ready:
			return
		self._apply_menu_volume()

	def _start_menu_music(self) -> None:
		if not self._music_ready or pygame is None:
			return
		if self._menu_music_path is None or not self._menu_music_path.exists():
			return
		try:
			self._apply_menu_volume()
			if pygame.mixer.music.get_busy():
				return
			self._music_path = self._menu_music_path
			pygame.mixer.music.load(str(self._music_path))
			pygame.mixer.music.play(loops=-1)
		except Exception:
			pass

	def _stop_menu_music(self) -> None:
		if pygame is None:
			return
		try:
			pygame.mixer.music.stop()
		except Exception:
			pass

	def _start_game_music(self, filename: str) -> None:
		if not self._music_ready or pygame is None:
			return
		path = Path(__file__).resolve().parent / "music-box" / filename
		if not path.exists():
			return
		try:
			self._apply_menu_volume()
			self._game_music_path = path
			self._music_path = path
			pygame.mixer.music.load(str(path))
			pygame.mixer.music.play(loops=-1)
		except Exception:
			pass

	def _stop_game_music(self) -> None:
		
		self._stop_menu_music()
		self._game_music_path = None

	def _on_menu_bg_resize(self, event: tk.Event) -> None:
		w = int(getattr(event, "width", 0) or 0)
		h = int(getattr(event, "height", 0) or 0)
		if w <= 1 or h <= 1:
			return
		image = self._menu_bg_source.resize((w, h), Image.Resampling.LANCZOS)
		self._menu_bg_tk = ImageTk.PhotoImage(image)
		if self._menu_bg_item is None:
			self._menu_bg_item = self._menu_bg_canvas.create_image(0, 0, anchor="nw", image=self._menu_bg_tk)
			self._menu_bg_canvas.tag_lower(self._menu_bg_item)
		else:
			self._menu_bg_canvas.itemconfig(self._menu_bg_item, image=self._menu_bg_tk)

	def _start_game(self) -> None:
		selection = self.game_var.get()
		handler = self.games.get(selection)
		if handler is None:
			messagebox.showinfo("Coming Soon", f"{selection} will be available in a future update.")
			return

		handler()

	def _show_instructions(self) -> None:
		selection = self.game_var.get()
		if selection == "Tower of Hanoi":
			dialog = (
				"Move all disks from the left peg to the right peg.\n"
				"- Only one disk moves at a time.\n"
				"- Never place a larger disk on top of a smaller disk."
			)
			messagebox.showinfo("How to Play", dialog)
		elif selection == "Parking Garage (Stacks & Queues)":
			messagebox.showinfo(
				"How to Play",
				(
					"Goal: Learn how a queue and stack work using vehicles.\n\n"
					"Basics:\n"
					"- The ENTRY QUEUE (right) is FIFO: first in, first out.\n"
					"- The GARAGE (left) is a STACK (LIFO): last parked is removed first.\n\n"
					"Controls:\n"
					"- Add to Queue: adds a vehicle into the entry queue.\n"
					"- Park Vehicle: moves the next queued vehicle into the garage (if space).\n"
					"- Process Queue: keeps parking vehicles until the garage is full or the queue is empty.\n"
					"- Remove Last: removes the most recently parked vehicle (stack pop).\n"
					"- Remove Selected: choose a vehicle from the dropdown, then remove it; vehicles above it temporarily move to the waiting area and return after.\n"
					"- Clear All: clears the queue, waiting area, and garage."
				),
			)
		elif selection == "Binary Tree Visualizer":
			messagebox.showinfo(
				"How to Play",
				(
					"Goal: Build a binary tree and visualize traversals.\n\n"
					"Building the tree:\n"
					"- Type a number into NODE VALUE, then click INSERT NODE.\n"
					"- RANDOM TREE creates a random tree.\n"
					"- CLEAR TREE removes all nodes.\n\n"
					"Traversals:\n"
					"- Use PRE-ORDER / IN-ORDER / POST-ORDER / LEVEL-ORDER to animate that traversal.\n"
					"- STOP ANIMATION cancels the current traversal animation.\n\n"
					"Tip: The traversal results are shown on the right panel."
				),
			)
		elif selection == "Binary Search Tree Simulator":
			messagebox.showinfo(
				"How to Play",
				(
					"Goal: Watch how numbers get inserted into a Binary Search Tree (BST).\n\n"
					"Steps:\n"
					"1) Type an integer and press Enter (or click Add Number).\n"
					"2) Repeat until you have at least 10 numbers (max 30).\n"
					"3) Click Start BST Simulation to animate the insertions.\n\n"
					"Rules:\n"
					"- Smaller numbers go LEFT, larger-or-equal go RIGHT.\n"
					"- The current node highlights as the algorithm compares values."
				),
			)
		else:
			messagebox.showinfo("How to Play", f"Instructions for {selection} will be added soon.")

	def _show_devs(self) -> None:
		if self.devs_window and self.devs_window.winfo_exists():
			self.devs_window.deiconify()
			self.devs_window.lift()
			self.devs_window.focus_force()
			return

		self.devs_window = tk.Toplevel(self.root)
		self.devs_window.title("Meet the Devs")
		self.devs_window.resizable(True, True)
		try:
			self.devs_window.state("zoomed")
		except tk.TclError:
			self.devs_window.geometry(
				f"{self.devs_window.winfo_screenwidth()}x{self.devs_window.winfo_screenheight()}+0+0"
			)
		self.devs_window.minsize(640, 480)
		self.devs_window.transient(self.root)
		self.devs_window.protocol("WM_DELETE_WINDOW", self.devs_window.destroy)
		self._devs_bg_source = Image.open("dev-picture/bg.jpg").convert("RGB")
		self._devs_bg_tk: ImageTk.PhotoImage | None = None
		self._devs_bg_item: int | None = None

		
		devs: list[tuple[str, str, str]] = [
			("Jian Cora", "dev-picture/jian.jpg", "#5b8def"),
			("Lenon Ninolla", "dev-picture/lenon.jpg", "#8f7cf4"),
			("Kyrie Tubog", "dev-picture/kyrie.jpg", "#f77ac9"),
			("Adrian Layson", "dev-picture/adrian.jpg", "#7bd389"),
		]

		self._devs_bg_canvas = tk.Canvas(self.devs_window, highlightthickness=0)
		self._devs_bg_canvas.pack(fill=tk.BOTH, expand=True)
		self._devs_bg_canvas.bind("<Configure>", self._on_devs_bg_resize)

		
		self._devs_title_id = self._devs_bg_canvas.create_text(
			0,
			0,
			text="LaCoTuNi",
			font=("Segoe UI", 22, "bold"),
			fill="black",
			anchor="n",
		)

		photo_size = 260
		self._dev_photo_images = []
		self._devs_people_items: list[tuple[int, int]] = []
		for name, photo_path, fallback_color in devs:
			try:
				image = Image.open(photo_path).convert("RGB")
				image = image.resize((photo_size, photo_size), Image.Resampling.LANCZOS)
				photo = ImageTk.PhotoImage(image)
				self._dev_photo_images.append(photo)
				img_id = self._devs_bg_canvas.create_image(0, 0, image=photo)
			except Exception:
				img_id = self._devs_bg_canvas.create_rectangle(
					0,
					0,
					photo_size,
					photo_size,
					fill=fallback_color,
					outline="",
				)

			name_id = self._devs_bg_canvas.create_text(0, 0, text=name, font=("Segoe UI", 14, "bold"), fill="black", anchor="n")
			self._devs_people_items.append((img_id, name_id))

		self._devs_close_button = ttk.Button(self._devs_bg_canvas, text="Close", command=self.devs_window.destroy, padding=(12, 10))
		self._devs_close_id = self._devs_bg_canvas.create_window(0, 0, anchor="n", window=self._devs_close_button)

		self.devs_window.update_idletasks()
		self._layout_devs_ui(self.devs_window.winfo_width(), self.devs_window.winfo_height(), photo_size)

	def _on_devs_bg_resize(self, event: tk.Event) -> None:
		w = int(getattr(event, "width", 0) or 0)
		h = int(getattr(event, "height", 0) or 0)
		if w <= 1 or h <= 1:
			return
		image = self._devs_bg_source.resize((w, h), Image.Resampling.LANCZOS)
		self._devs_bg_tk = ImageTk.PhotoImage(image)
		if self._devs_bg_item is None:
			self._devs_bg_item = self._devs_bg_canvas.create_image(0, 0, anchor="nw", image=self._devs_bg_tk)
			self._devs_bg_canvas.tag_lower(self._devs_bg_item)
		else:
			self._devs_bg_canvas.itemconfig(self._devs_bg_item, image=self._devs_bg_tk)
		if hasattr(self, "_devs_people_items"):
			self._layout_devs_ui(w, h, 260)

	def _layout_devs_ui(self, w: int, h: int, photo_size: int) -> None:
		if w <= 1 or h <= 1:
			return
		if not hasattr(self, "_devs_people_items"):
			return

		cx = w // 2
		cy = h // 2
		gap_x = 220
		gap_y = 160
		name_gap = 18

		left_x = cx - (photo_size // 2) - (gap_x // 2)
		right_x = cx + (photo_size // 2) + (gap_x // 2)
		top_y = cy - (photo_size // 2) - (gap_y // 2)
		bottom_y = cy + (photo_size // 2) + (gap_y // 2)

		positions = [
			(left_x, top_y),
			(right_x, top_y),
			(left_x, bottom_y),
			(right_x, bottom_y),
		]

		top_edge = top_y - (photo_size // 2)
		title_y = max(20, top_edge - 50)
		self._devs_bg_canvas.coords(self._devs_title_id, cx, title_y)

		for (img_id, name_id), (x, y) in zip(self._devs_people_items, positions, strict=False):
			
			if self._devs_bg_canvas.type(img_id) == "rectangle":
				x0 = x - photo_size // 2
				y0 = y - photo_size // 2
				self._devs_bg_canvas.coords(img_id, x0, y0, x0 + photo_size, y0 + photo_size)
			else:
				self._devs_bg_canvas.coords(img_id, x, y)
			self._devs_bg_canvas.coords(name_id, x, y + (photo_size // 2) + name_gap)

		close_y = min(h - 70, bottom_y + (photo_size // 2) + 90)
		self._devs_bg_canvas.coords(self._devs_close_id, cx, close_y)

	def _on_game_close(self) -> None:
		self._close_game_window()
		self._show_menu()

	def _on_menu_close(self) -> None:
		self._close_game_window()
		self._stop_menu_music()
		if pygame is not None:
			try:
				pygame.mixer.quit()
			except Exception:
				pass
		self.root.destroy()

	def _close_game_window(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.destroy()
		self.game_window = None
		
		self._stop_game_music()

	def _show_menu(self) -> None:
		self.root.deiconify()

		def _restore_fullscreen() -> None:
			try:
				self.root.state("zoomed")
			except tk.TclError:
				self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
			self.root.focus_force()
			self._start_menu_music()

		self.root.after(0, _restore_fullscreen)

	def _launch_hanoi(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.focus_set()
			return

		
		self._stop_menu_music()
		self.root.withdraw()
		self.game_window = tk.Toplevel(self.root)
		self.game_window.protocol("WM_DELETE_WINDOW", self._on_game_close)
		self._start_game_music("Pokemon RubySapphireEmerald- Littleroot Town.mp3")
		HanoiApp(self.game_window, on_exit=self._back_to_menu)

	def _launch_parking_garage(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.focus_set()
			return

		
		self._stop_menu_music()
		self.root.withdraw()
		self.game_window = tk.Toplevel(self.root)
		self.game_window.protocol("WM_DELETE_WINDOW", self._on_game_close)
		self._start_game_music("Married Life.mp3")
		ParkingGarageApp(self.game_window, on_exit=self._back_to_menu)

	def _launch_binary_tree(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.focus_set()
			return

		self._stop_menu_music()
		self.root.withdraw()
		self.game_window = tk.Toplevel(self.root)
		self.game_window.protocol("WM_DELETE_WINDOW", self._on_game_close)
		self._start_game_music("Terraria Music - Alternate Day.mp3")
		TreeVisualizer(self.game_window, on_exit=self._back_to_menu)

	def _launch_bst(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.focus_set()
			return

		self._stop_menu_music()
		self.root.withdraw()
		self.game_window = tk.Toplevel(self.root)
		self.game_window.protocol("WM_DELETE_WINDOW", self._on_game_close)
		self._start_game_music("music.ogg")
		BSTApp(self.game_window, on_exit=self._back_to_menu)

	def _back_to_menu(self) -> None:
		if self.game_window and self.game_window.winfo_exists():
			self.game_window.protocol("WM_DELETE_WINDOW", lambda: None)
			self.game_window.destroy()
		self.game_window = None
		self._stop_game_music()
		self._show_menu()


def main() -> None:
	root = tk.Tk()
	MenuApp(root)
	root.mainloop()


if __name__ == "__main__":
	main()
