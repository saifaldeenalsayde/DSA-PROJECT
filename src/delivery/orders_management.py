import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
orders_file_path = BASE_DIR / "data" / "processed" / "orders.json"

class OrderManager:
    def __init__(self):
        self.big_orders_dict = {}

    def add_order(self, order_data):
        order_id = order_data.get("order_id")
        if not order_id or order_id in self.big_orders_dict:
            return False

        small_order_dict = {
            "order_id": order_id,
            "name": order_data.get("name"),
            "start_stop": order_data.get("start_stop"),
            "priority": order_data.get("priority"),
            "status": order_data.get("status") or "pending",
        }
        self.big_orders_dict[order_id] = small_order_dict
        return True

    def start_batch(self, batch_list):
        for small_order_dict in batch_list:
            if small_order_dict["status"] == "pending":
                small_order_dict["status"] = "in progress"

    def deliver_next_order(self, batch_list):
        for small_order_dict in batch_list:
            if small_order_dict["status"] == "in progress":
                small_order_dict["status"] = "delivered"
                return small_order_dict
        return None

    def cancel_next_order(self, batch_list):
            for small_order_dict in batch_list:
                if small_order_dict["status"] == "in progress":
                    small_order_dict["status"] = "canceled"
                    return small_order_dict
            return None
    
    def get_batch_with_labels(self, batch_list):
        labeled_batch = []
        for small_order_dict in batch_list:
            labeled_batch.append({
                "order_id": small_order_dict["order_id"],
                "name": small_order_dict["name"],
                "start_stop": small_order_dict["start_stop"],
                "priority": small_order_dict["priority"],
                "status": small_order_dict["status"],
            })
        return labeled_batch

    def show_batch(self, batch_list):
        for small_order_dict in batch_list:
            print(
                f"order_id: {small_order_dict['order_id']} | "
                f"name: {small_order_dict['name']} | "
                f"start_stop: {small_order_dict['start_stop']} | "
                f"priority: {small_order_dict['priority']} | "
                f"status: {small_order_dict['status']}"
            )

def load_next_pending_batch_from_file(orders_file_path, order_manager, batch_size=5):
    with open(orders_file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    orders_list = data if isinstance(data, list) else data.get("orders", [])
    batch_list = []

    for raw_order in orders_list:
        order_id = raw_order.get("order_id")
        existing = order_manager.big_orders_dict.get(order_id)

        if existing:
            if existing["status"] == "pending":
                batch_list.append(existing)
        elif (raw_order.get("status") or "pending") == "pending":
            if order_manager.add_order(raw_order):
                batch_list.append(order_manager.big_orders_dict[order_id])

        if len(batch_list) == batch_size:
            break

    return batch_list, not isinstance(data, list)

def save_orders_file(orders_file_path, order_manager, wrapped_in_dict=False):
    with open(orders_file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    file_orders = data if isinstance(data, list) else data.get("orders", [])
    updated_orders = [
        order_manager.big_orders_dict.get(item.get("order_id"), item)
        for item in file_orders
    ]

    output = {"orders": updated_orders} if wrapped_in_dict else updated_orders
    with open(orders_file_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    order_manager = OrderManager()

    current_batch_list, is_wrapped = load_next_pending_batch_from_file(orders_file_path, order_manager, 5)
    order_manager.show_batch(current_batch_list)
    print(order_manager.get_batch_with_labels(current_batch_list))

    order_manager.start_batch(current_batch_list)
    save_orders_file(orders_file_path, order_manager, is_wrapped)

    order_manager.deliver_next_order(current_batch_list)
    save_orders_file(orders_file_path, order_manager, is_wrapped)

    order_manager.deliver_next_order(current_batch_list)
    save_orders_file(orders_file_path, order_manager, is_wrapped)

    order_manager.cancel_next_order(current_batch_list)
    save_orders_file(orders_file_path, order_manager, is_wrapped)

    order_manager.cancel_next_order(current_batch_list)
    save_orders_file(orders_file_path, order_manager, is_wrapped)