from collections import deque, defaultdict
from dataclasses import dataclass, field
from typing import List, Dict, Optional
import csv
import os
import uuid
import time

PRICE_PER_STATION = 5

@dataclass
class Station:
    id: int
    name: str
    def to_row(self):
        return [str(self.id), self.name]

@dataclass
class Line:
    id: int
    name: str
    station_ids: List[int] = field(default_factory=list)
    def to_row(self):
        return [str(self.id), self.name, ",".join(map(str, self.station_ids))]

@dataclass
class Ticket:
    ticket_id: str
    origin_id: int
    dest_id: int
    price: int
    path: List[int]
    timestamp: float
    def to_row(self):
        return [self.ticket_id, str(self.origin_id), str(self.dest_id),
                str(self.price), ",".join(map(str, self.path)), str(self.timestamp)]

class MetroSystem:
    def __init__(self, stations_csv="stations.csv", lines_csv="lines.csv", tickets_csv="tickets.csv"):
        self.stations_csv = stations_csv
        self.lines_csv = lines_csv
        self.tickets_csv = tickets_csv
        self.stations: Dict[int, Station] = {}
        self.lines: Dict[int, Line] = {}
        self.station_name_to_id: Dict[str, int] = {}
        self.tickets: List[Ticket] = []
        self.adj: Dict[int, List[int]] = defaultdict(list)
        self.station_lines: Dict[int, List[int]] = defaultdict(list)
        self._ensure_csvs_exist()
        self.load_all()

    def _ensure_csvs_exist(self):
        if not os.path.exists(self.stations_csv) or not os.path.exists(self.lines_csv):
            self._create_sample_data()
        if not os.path.exists(self.tickets_csv):
            with open(self.tickets_csv, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["ticket_id", "origin_id", "dest_id", "price", "path", "timestamp"])

    def _create_sample_data(self):
        sample_stations = [
            Station(1, "Central"), Station(2, "North St"), Station(3, "Union"),
            Station(4, "East End"), Station(5, "Harbor"), Station(6, "West Park"),
            Station(7, "City Hall"), Station(8, "Museum"),
        ]
        sample_lines = [
            Line(1, "Red Line", [1, 2, 3, 4, 5]),
            Line(2, "Blue Line", [6, 3, 7, 8]),
        ]
        with open(self.stations_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "name"])
            for s in sample_stations:
                w.writerow(s.to_row())
        with open(self.lines_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "name", "stations"])
            for L in sample_lines:
                w.writerow(L.to_row())

    def load_all(self):
        self.load_stations()
        self.load_lines()
        self.build_graph()
        self.load_tickets()

    def load_stations(self):
        self.stations.clear()
        self.station_name_to_id.clear()
        with open(self.stations_csv, newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                sid = int(row["id"])
                s = Station(sid, row["name"])
                self.stations[sid] = s
                self.station_name_to_id[row["name"].lower()] = sid

    def load_lines(self):
        self.lines.clear()
        with open(self.lines_csv, newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                lid = int(row["id"])
                station_ids = [int(x) for x in row["stations"].split(",") if x.strip()]
                L = Line(lid, row["name"], station_ids)
                self.lines[lid] = L

    def build_graph(self):
        self.adj = defaultdict(list)
        self.station_lines = defaultdict(list)
        for lid, line in self.lines.items():
            for i in range(len(line.station_ids)):
                sid = line.station_ids[i]
                self.station_lines[sid].append(lid)
                if i + 1 < len(line.station_ids):
                    sid2 = line.station_ids[i + 1]
                    if sid2 not in self.adj[sid]:
                        self.adj[sid].append(sid2)
                    if sid not in self.adj[sid2]:
                        self.adj[sid2].append(sid)

    def load_tickets(self):
        self.tickets = []
        if not os.path.exists(self.tickets_csv):
            return
        with open(self.tickets_csv, newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                path = [int(x) for x in row["path"].split(",")] if row["path"] else []
                t = Ticket(row["ticket_id"], int(row["origin_id"]), int(row["dest_id"]),
                           int(row["price"]), path, float(row["timestamp"]))
                self.tickets.append(t)

    def save_ticket(self, ticket: Ticket):
        with open(self.tickets_csv, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(ticket.to_row())
        self.tickets.append(ticket)

    def list_stations(self):
        print("Stations:")
        for sid in sorted(self.stations.keys()):
            s = self.stations[sid]
            lines = [self.lines[lid].name for lid in self.station_lines.get(sid, [])]
            extra = f" (lines: {', '.join(lines)})" if lines else ""
            print(f"  [{sid}] {s.name}{extra}")

    def _get_station_id_from_input(self, prompt) -> Optional[int]:
        user = input(prompt).strip()
        if user == "":
            return None
        if user.isdigit():
            sid = int(user)
            if sid in self.stations:
                return sid
            print("No station with that id")
            return None
        sid = self.station_name_to_id.get(user.lower())
        if sid is None:
            print("No station with that name.")
        return sid

    def bfs_shortest_path(self, origin_id: int, dest_id: int) -> Optional[List[int]]:
        if origin_id == dest_id:
            return [origin_id]
        q = deque([origin_id])
        prev = {origin_id: None}
        while q:
            cur = q.popleft()
            for nb in self.adj.get(cur, []):
                if nb not in prev:
                    prev[nb] = cur
                    if nb == dest_id:
                        path = []
                        at = dest_id
                        while at is not None:
                            path.append(at)
                            at = prev[at]
                        return list(reversed(path))
                    q.append(nb)
        return None

    def compute_price(self, path: List[int]) -> int:
        if not path or len(path) == 1:
            return 0
        return (len(path) - 1) * PRICE_PER_STATION

    def generate_transfer_instructions(self, path: List[int]) -> List[str]:
        if not path or len(path) == 1:
            return ["No travel needed (origin == destination)."]
        edge_lines = []
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            common = []
            for lid, line in self.lines.items():
                ids = line.station_ids
                for idx in range(len(ids) - 1):
                    if (ids[idx] == a and ids[idx + 1] == b) or (ids[idx] == b and ids[idx + 1] == a):
                        common.append(lid)
                        break
            edge_lines.append(common)
        chosen_lines = []
        prev_line = None
        for candidates in edge_lines:
            pick = prev_line if prev_line in candidates else candidates[0]
            chosen_lines.append(pick)
            prev_line = pick
        segments = []
        seg_start_idx = 0
        seg_line = chosen_lines[0]
        for i in range(1, len(chosen_lines)):
            if chosen_lines[i] != seg_line:
                segments.append((seg_line, path[seg_start_idx], path[i]))
                seg_start_idx = i
                seg_line = chosen_lines[i]
        segments.append((seg_line, path[seg_start_idx], path[-1]))
        instructions = []
        for idx, (lid, start_sid, end_sid) in enumerate(segments):
            instructions.append(
                f"Take {self.lines[lid].name} from {self.stations[start_sid].name} to {self.stations[end_sid].name}."
            )
            if idx < len(segments) - 1:
                instructions.append(f"  Transfer at {self.stations[end_sid].name}.")
        return instructions

    def buy_ticket_interactive(self):
        print("\n--- Buy ticket ---")
        print("Enter origin station (id or name):")
        origin_id = self._get_station_id_from_input("> ")
        if origin_id is None:
            print("Aborted.")
            return
        print("Enter destination station (id or name):")
        dest_id = self._get_station_id_from_input("> ")
        if dest_id is None:
            print("Aborted.")
            return
        path = self.bfs_shortest_path(origin_id, dest_id)
        if path is None:
            print("No route found between the selected stations.")
            return
        price = self.compute_price(path)
        print("\nShortest path:")
        print(" -> ".join(self.stations[sid].name for sid in path))
        print(f"Stations crossed (edges): {len(path) - 1}")
        print(f"Price: {price} units")
        instructions = self.generate_transfer_instructions(path)
        print("\nRoute instructions:")
        for line in instructions:
            print(" ", line)
        confirm = input("\nConfirm purchase? (y/n): ").strip().lower()
        if confirm != "y":
            print("Purchase cancelled.")
            return
        ticket = Ticket(str(uuid.uuid4()), origin_id, dest_id, price, path, time.time())
        self.save_ticket(ticket)
        print(f"Ticket purchased! Ticket ID: {ticket.ticket_id}")

    def show_tickets(self):
        if not self.tickets:
            print("No tickets purchased yet.")
            return
        print("\nPurchased tickets:")
        for t in self.tickets:
            print(f"- Ticket {t.ticket_id}: {self.stations[t.origin_id].name} -> {self.stations[t.dest_id].name} | Price: {t.price} | {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t.timestamp))}")
            print(f"  Path: {' -> '.join(self.stations[sid].name for sid in t.path)}")

    def show_graphical_map(self):
        try:
            import networkx as nx
            import matplotlib.pyplot as plt
        except Exception:
            print("Graphical view requires matplotlib and networkx.")
            return
        G = nx.Graph()
        for sid in self.stations:
            G.add_node(sid, label=self.stations[sid].name)
        for sid, neighbors in self.adj.items():
            for nb in neighbors:
                G.add_edge(sid, nb)
        pos = nx.spring_layout(G, seed=42)
        plt.figure(figsize=(10, 7))
        nx.draw(G, pos, with_labels=True, labels={sid: self.stations[sid].name})
        colors = ["red", "blue", "green", "orange", "purple"]
        for i, line in self.lines.items():
            edges = [(line.station_ids[j], line.station_ids[j+1]) for j in range(len(line.station_ids) - 1)]
            nx.draw_networkx_edges(G, pos, edgelist=edges, width=3, edge_color=colors[i % len(colors)])
        plt.title("Metro Map")
        plt.axis("off")
        plt.show()

    def run_cli(self):
        menu = """\n--- Metro CLI ---
1) List stations
2) Buy ticket
3) View purchased tickets
4) Show graphical map
5) Exit
Choose an option (1-5): """
        while True:
            choice = input(menu).strip()
            if choice == "1":
                self.list_stations()
            elif choice == "2":
                self.buy_ticket_interactive()
            elif choice == "3":
                self.show_tickets()
            elif choice == "4":
                self.show_graphical_map()
            elif choice == "5":
                break
            else:
                print("Invalid choice.")

def main():
    ms = MetroSystem()
    ms.run_cli()

if __name__ == "__main__":
    main()
