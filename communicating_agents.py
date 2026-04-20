"""
CSC Mini Project - #24: Communicating Agents for Searching Networks
Author: [Your Name]
Description: Simulates multiple AI agents that communicate with each other
             to search for a target node in a network graph.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import random
import time
import threading
import math


# ─────────────────────────────────────────────
#  AGENT CLASS
# ─────────────────────────────────────────────
class Agent:
    def __init__(self, agent_id, start_node, network, shared_memory, log_func):
        self.id = agent_id
        self.current_node = start_node
        self.network = network          # dict: {node: [neighbours]}
        self.shared_memory = shared_memory  # set of visited nodes (shared across agents)
        self.log = log_func
        self.path = [start_node]
        self.found = False
        self.active = True

    def communicate(self):
        """Mark current node as visited in shared memory (broadcast to all agents)."""
        self.shared_memory.add(self.current_node)

    def move(self, target):
        """Move to an unvisited neighbour. Return True if target found."""
        neighbours = self.network.get(self.current_node, [])
        unvisited = [n for n in neighbours if n not in self.shared_memory]

        if not unvisited:
            # Backtrack — try any neighbour
            unvisited = neighbours

        if not unvisited:
            self.active = False
            return False

        next_node = random.choice(unvisited)
        self.current_node = next_node
        self.path.append(next_node)
        self.communicate()

        self.log(f"Agent {self.id} moved to Node {next_node}")

        if next_node == target:
            self.found = True
            self.active = False
            return True
        return False


# ─────────────────────────────────────────────
#  NETWORK BUILDER
# ─────────────────────────────────────────────
def build_random_network(num_nodes=12, extra_edges=6):
    """Build a connected random graph."""
    nodes = list(range(num_nodes))
    network = {n: [] for n in nodes}

    # Ensure connectivity: chain first
    shuffled = nodes[:]
    random.shuffle(shuffled)
    for i in range(len(shuffled) - 1):
        a, b = shuffled[i], shuffled[i + 1]
        if b not in network[a]:
            network[a].append(b)
            network[b].append(a)

    # Add random extra edges
    for _ in range(extra_edges):
        a, b = random.sample(nodes, 2)
        if b not in network[a]:
            network[a].append(b)
            network[b].append(a)

    return network


# ─────────────────────────────────────────────
#  GUI APPLICATION
# ─────────────────────────────────────────────
class AgentSimApp:
    AGENT_COLORS = ["#e74c3c", "#3498db", "#2ecc71", "#f39c12"]
    NODE_RADIUS = 22
    SPEED = 0.6  # seconds between steps

    def __init__(self, root):
        self.root = root
        self.root.title("Communicating Agents — Network Search Simulation")
        self.root.configure(bg="#1e1e2e")
        self.root.resizable(True, True)

        self.network = {}
        self.node_positions = {}
        self.num_nodes = 12
        self.num_agents = 2
        self.target_node = None
        self.agents = []
        self.shared_memory = set()
        self.running = False
        self.sim_thread = None

        self._build_ui()
        self._new_network()

    # ── UI LAYOUT ──────────────────────────────
    def _build_ui(self):
        # Top control bar
        ctrl = tk.Frame(self.root, bg="#2a2a3e", pady=8)
        ctrl.pack(fill=tk.X, padx=10, pady=(10, 0))

        tk.Label(ctrl, text="Nodes:", bg="#2a2a3e", fg="white",
                 font=("Helvetica", 10)).pack(side=tk.LEFT, padx=(10, 2))
        self.nodes_var = tk.IntVar(value=12)
        tk.Spinbox(ctrl, from_=6, to=20, textvariable=self.nodes_var,
                   width=4, font=("Helvetica", 10)).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(ctrl, text="Agents:", bg="#2a2a3e", fg="white",
                 font=("Helvetica", 10)).pack(side=tk.LEFT, padx=(0, 2))
        self.agents_var = tk.IntVar(value=2)
        tk.Spinbox(ctrl, from_=1, to=4, textvariable=self.agents_var,
                   width=4, font=("Helvetica", 10)).pack(side=tk.LEFT, padx=(0, 10))

        tk.Button(ctrl, text="🔀  New Network", command=self._new_network,
                  bg="#6c5ce7", fg="white", font=("Helvetica", 10, "bold"),
                  relief=tk.FLAT, padx=10).pack(side=tk.LEFT, padx=5)

        self.start_btn = tk.Button(ctrl, text="▶  Start Search", command=self._start,
                                   bg="#00b894", fg="white", font=("Helvetica", 10, "bold"),
                                   relief=tk.FLAT, padx=10)
        self.start_btn.pack(side=tk.LEFT, padx=5)

        tk.Button(ctrl, text="⏹  Reset", command=self._reset,
                  bg="#d63031", fg="white", font=("Helvetica", 10, "bold"),
                  relief=tk.FLAT, padx=10).pack(side=tk.LEFT, padx=5)

        # Status label
        self.status_var = tk.StringVar(value="Press 'New Network' then 'Start Search'")
        tk.Label(ctrl, textvariable=self.status_var, bg="#2a2a3e",
                 fg="#fdcb6e", font=("Helvetica", 10, "italic")).pack(side=tk.RIGHT, padx=15)

        # Main area: canvas + log panel
        main = tk.Frame(self.root, bg="#1e1e2e")
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.canvas = tk.Canvas(main, bg="#12121f", highlightthickness=0,
                                width=620, height=460)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Right panel
        right = tk.Frame(main, bg="#1e1e2e", width=220)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))
        right.pack_propagate(False)

        tk.Label(right, text="📡  Agent Log", bg="#1e1e2e", fg="#a29bfe",
                 font=("Helvetica", 11, "bold")).pack(anchor=tk.W, pady=(0, 4))

        self.log_box = tk.Text(right, bg="#12121f", fg="#dfe6e9",
                               font=("Courier", 9), state=tk.DISABLED,
                               wrap=tk.WORD, relief=tk.FLAT)
        self.log_box.pack(fill=tk.BOTH, expand=True)

        scroll = ttk.Scrollbar(right, command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=scroll.set)

        # Legend
        leg = tk.Frame(self.root, bg="#1e1e2e")
        leg.pack(fill=tk.X, padx=10, pady=(0, 8))
        items = [("⬤ Unvisited", "#4a4a6a"), ("⬤ Visited", "#636e72"),
                 ("⬤ Target", "#fdcb6e"), ("⬤ Agent", None)]
        for i, (label, color) in enumerate(items):
            c = self.AGENT_COLORS[0] if color is None else color
            tk.Label(leg, text=label, bg="#1e1e2e", fg=c,
                     font=("Helvetica", 9)).pack(side=tk.LEFT, padx=12)

    # ── NETWORK GENERATION ─────────────────────
    def _new_network(self):
        self._reset()
        self.num_nodes = self.nodes_var.get()
        self.num_agents = self.agents_var.get()
        self.network = build_random_network(self.num_nodes, extra_edges=self.num_nodes // 2)
        self._compute_positions()
        self.target_node = random.randint(0, self.num_nodes - 1)
        self._draw_network()
        self.status_var.set(f"Target: Node {self.target_node}  |  Agents: {self.num_agents}")
        self._log(f"New network created. Nodes: {self.num_nodes}")
        self._log(f"🎯 Target node is: {self.target_node}")

    def _compute_positions(self):
        """Place nodes in a circle on the canvas."""
        self.node_positions = {}
        cx, cy, r = 310, 230, 180
        for i in range(self.num_nodes):
            angle = 2 * math.pi * i / self.num_nodes - math.pi / 2
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            self.node_positions[i] = (x, y)

    # ── DRAWING ────────────────────────────────
    def _draw_network(self, agent_positions=None):
        self.canvas.delete("all")
        R = self.NODE_RADIUS

        # Draw edges
        for node, neighbours in self.network.items():
            x1, y1 = self.node_positions[node]
            for nb in neighbours:
                if nb > node:
                    x2, y2 = self.node_positions[nb]
                    self.canvas.create_line(x1, y1, x2, y2,
                                            fill="#3d3d5c", width=2)

        # Draw nodes
        for node, (x, y) in self.node_positions.items():
            if node == self.target_node:
                color = "#fdcb6e"
                outline = "#f9ca24"
                txt_color = "#2d3436"
            elif node in self.shared_memory:
                color = "#636e72"
                outline = "#b2bec3"
                txt_color = "white"
            else:
                color = "#4a4a6a"
                outline = "#a29bfe"
                txt_color = "white"

            self.canvas.create_oval(x - R, y - R, x + R, y + R,
                                    fill=color, outline=outline, width=2)
            self.canvas.create_text(x, y, text=str(node),
                                    fill=txt_color, font=("Helvetica", 10, "bold"))

        # Draw agents
        if agent_positions:
            for idx, (node, color) in enumerate(agent_positions):
                x, y = self.node_positions[node]
                offset = (idx - len(agent_positions) / 2) * 10
                self.canvas.create_oval(x - 10 + offset, y - 10,
                                        x + 10 + offset, y + 10,
                                        fill=color, outline="white", width=2)
                self.canvas.create_text(x + offset, y, text=f"A{idx+1}",
                                        fill="white", font=("Helvetica", 7, "bold"))

    # ── SIMULATION ─────────────────────────────
    def _start(self):
        if self.running or not self.network:
            return
        self.running = True
        self.start_btn.config(state=tk.DISABLED)
        self.shared_memory = set()

        start_nodes = random.sample(range(self.num_nodes), self.num_agents)
        self.agents = []
        for i, start in enumerate(start_nodes):
            agent = Agent(i + 1, start, self.network,
                          self.shared_memory, self._log)
            self.agents.append(agent)
            self.shared_memory.add(start)
            self._log(f"Agent {i+1} starts at Node {start} ({self.AGENT_COLORS[i]})")

        self.sim_thread = threading.Thread(target=self._run_simulation, daemon=True)
        self.sim_thread.start()

    def _run_simulation(self):
        max_steps = 80
        for step in range(max_steps):
            if not self.running:
                break

            found_by = None
            for agent in self.agents:
                if not agent.active:
                    continue
                result = agent.move(self.target_node)
                if result:
                    found_by = agent
                    break

            # Update canvas
            positions = [(a.current_node, self.AGENT_COLORS[i])
                         for i, a in enumerate(self.agents)]
            self.root.after(0, lambda p=positions: self._draw_network(p))

            if found_by:
                msg = (f"✅ Agent {found_by.id} FOUND target Node "
                       f"{self.target_node} in {step+1} steps!\n"
                       f"Path: {' → '.join(map(str, found_by.path))}")
                self.root.after(0, lambda m=msg: self._finish(m, success=True))
                return

            if all(not a.active for a in self.agents):
                self.root.after(0, lambda: self._finish(
                    "❌ All agents exhausted. Target not found.", success=False))
                return

            time.sleep(self.SPEED)

        self.root.after(0, lambda: self._finish("⏱ Max steps reached.", success=False))

    def _finish(self, message, success):
        self.running = False
        self.start_btn.config(state=tk.NORMAL)
        color = "#00b894" if success else "#d63031"
        self.status_var.set(message)
        self._log("\n" + message)
        if success:
            messagebox.showinfo("Search Complete", message)

    def _reset(self):
        self.running = False
        self.agents = []
        self.shared_memory = set()
        self.canvas.delete("all")
        if self.network:
            self._draw_network()
        self.start_btn.config(state=tk.NORMAL)
        self.status_var.set("Ready.")

    # ── LOGGING ────────────────────────────────
    def _log(self, message):
        def _append():
            self.log_box.config(state=tk.NORMAL)
            self.log_box.insert(tk.END, message + "\n")
            self.log_box.see(tk.END)
            self.log_box.config(state=tk.DISABLED)
        self.root.after(0, _append)


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app = AgentSimApp(root)
    root.mainloop()