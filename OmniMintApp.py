import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import json, os, time, hashlib, random, string, threading, pickle
from datetime import datetime

# -------- CONFIG ---------
COIN_NAME = "OmniMint"
SYMBOL = "NMC"
INITIAL_BALANCE = 2.0
BLOCK_REWARD = 1.0
TX_FEE = 0.1
MAX_TXS_PER_BLOCK = 5
POW_DIFFICULTY_PREFIX = "00"   
DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
MEMPOOL_FILE = os.path.join(DATA_DIR, "mempool.json")
BLOCKCHAIN_FILE = os.path.join(DATA_DIR, "blockchain.pkl")


os.makedirs(DATA_DIR, exist_ok=True)

# Storage helpers
# --------------------
def atomic_write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)

def load_users():
    if not os.path.exists(USERS_FILE):
        atomic_write_json(USERS_FILE, {})
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    atomic_write_json(USERS_FILE, users)

def load_mempool():
    if not os.path.exists(MEMPOOL_FILE):
        atomic_write_json(MEMPOOL_FILE, [])
        return []
    with open(MEMPOOL_FILE, "r") as f:
        return json.load(f)

def save_mempool(mempool):
    atomic_write_json(MEMPOOL_FILE, mempool)

def load_chain():
    if not os.path.exists(BLOCKCHAIN_FILE):
        genesis = [{
            "index": 0,
            "timestamp": datetime.utcnow().isoformat(),
            "transactions": [],
            "previous_hash": "0"*64,
            "nonce": 0,
            "hash": hashlib.sha256(b"genesis").hexdigest(),
            "miner": None
        }]
        with open(BLOCKCHAIN_FILE, "wb") as f:
            pickle.dump(genesis, f)
        return genesis
    with open(BLOCKCHAIN_FILE, "rb") as f:
        return pickle.load(f)

def save_chain(chain):
    tmp = BLOCKCHAIN_FILE + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(chain, f)
    os.replace(tmp, BLOCKCHAIN_FILE)

# Utility helpers
# ----------------------
def wallet_addr():
    return "NMC_" + ''.join(random.choice(string.ascii_uppercase + string.digits) for _ in range(12))

def gen_txid():
    return hashlib.sha256(str(time.time()).encode() + os.urandom(8)).hexdigest()[:12]

def compute_hash_for_block(block_dict):
    b = {k: block_dict[k] for k in block_dict if k != "hash"}
    block_string = json_string(b)
    return hashlib.sha256(block_string.encode()).hexdigest()

def json_string(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'))

#Logic
# ---------------------
def create_user(username, password):
    users = load_users()
    if username in users:
        return False, "Username exists"
    addr = wallet_addr()
    users[username] = {
        "password": password,
        "wallet": addr,
        "balance": float(INITIAL_BALANCE)
    }
    save_users(users)
    return True, addr

def check_credentials(username, password):
    users = load_users()
    if username not in users:
        return False, "no_user"
    if users[username]["password"] != password:
        return False, "bad_pass"
    return True, users[username]

def create_transaction(sender_user, to_wallet, amount):
    users = load_users()
    mempool = load_mempool()
    if sender_user not in users:
        return False, "sender not found"
    sender_wallet = users[sender_user]["wallet"]
    try:
        amount = float(amount)
    except:
        return False, "invalid amount"
    if amount <= 0:
        return False, "amount must be positive"
    pending_out = sum(tx["amount"] + tx.get("fee", TX_FEE)
                      for tx in mempool if tx["from_wallet"] == sender_wallet)
    available = users[sender_user]["balance"] - pending_out
    if available < amount + TX_FEE - 1e-9:
        return False, f"insufficient available balance (available {available:.2f})"
    tx = {
        "txid": gen_txid(),
        "from_wallet": sender_wallet,
        "to_wallet": to_wallet,
        "amount": amount,
        "fee": TX_FEE,
        "timestamp": datetime.utcnow().isoformat()
    }
    mempool.append(tx)
    save_mempool(mempool)
    return True, tx

def prepare_block(selected_tx_indices, miner_username):
    mempool = load_mempool()
    users = load_users()
    chain = load_chain()
    selected_indices_sorted = sorted(selected_tx_indices)
    block_txs = []
    invalid = []
    for idx in selected_indices_sorted:
        if idx < 1 or idx > len(mempool):
            invalid.append(idx)
            continue
        block_txs.append(mempool[idx-1])
    pending_outs = {}
    for tx in mempool:
        if tx in block_txs:
            continue
        pending_outs.setdefault(tx["from_wallet"], 0.0)
        pending_outs[tx["from_wallet"]] += tx["amount"] + tx.get("fee", TX_FEE)
    validated_txs = []
    for tx in block_txs:
        sender_wallet = tx["from_wallet"]
        sender_user = None
        for u, info in users.items():
            if info["wallet"] == sender_wallet:
                sender_user = u
                break
        if sender_user is None:
            continue
        available = users[sender_user]["balance"] - pending_outs.get(sender_wallet, 0.0)
        if available + 1e-9 >= tx["amount"] + tx.get("fee", TX_FEE):
            validated_txs.append(tx)
    prev_hash = chain[-1]["hash"]
    block = {
        "index": len(chain),
        "timestamp": datetime.utcnow().isoformat(),
        "transactions": validated_txs,
        "previous_hash": prev_hash,
        "nonce": 0,
        "hash": "",
        "miner": users[miner_username]["wallet"]
    }
    return block, validated_txs

def apply_block_and_reward(block, validated_txs, miner_username):
    users = load_users()
    mempool = load_mempool()
    chain = load_chain()
    fees_collected = 0.0
    for tx in validated_txs:
        sender_wallet = tx["from_wallet"]
        to_wallet = tx["to_wallet"]
        amount = tx["amount"]
        fee = tx.get("fee", TX_FEE)
        sender_user = None
        receiver_user = None
        for u, info in users.items():
            if info["wallet"] == sender_wallet:
                sender_user = u
            if info["wallet"] == to_wallet:
                receiver_user = u
        if sender_user:
            users[sender_user]["balance"] -= (amount + fee)
        if receiver_user:
            users[receiver_user]["balance"] += amount
        fees_collected += fee
    reward_total = BLOCK_REWARD + fees_collected
    users[miner_username]["balance"] += reward_total
    new_mempool = [tx for tx in mempool if tx not in validated_txs]
    chain.append(block)
    save_chain(chain)
    save_mempool(new_mempool)
    save_users(users)
    return reward_total

# GUI
# -------------------
class OmniMintApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{COIN_NAME} ({SYMBOL}) - Blockchain Simulator")
        self.geometry("900x600")
        self.resizable(False, False)
        self.current_user = None
        self.frames = {}
        for F in (LoginFrame, SignupFrame, DashboardFrame, SendFrame, MempoolFrame, BlockchainFrame):
            frame = F(self)
            self.frames[F.__name__] = frame
            frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.show_frame("LoginFrame")

    def show_frame(self, name):
        frame = self.frames[name]
        frame.tkraise()

class LoginFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text=f"{COIN_NAME} ({SYMBOL})", font=("Helvetica", 20), bg="#e9f7ef").pack(pady=20)
        frm = tk.Frame(self, bg="#e9f7ef")
        frm.pack(pady=10)
        tk.Label(frm, text="Username:", bg="#e9f7ef").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        tk.Label(frm, text="Password:", bg="#e9f7ef").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.user_entry = tk.Entry(frm); self.user_entry.grid(row=0, column=1)
        self.pass_entry = tk.Entry(frm, show="*"); self.pass_entry.grid(row=1, column=1)
        tk.Button(self, text="Login", width=12, command=self.login, bg="#2e7d32", fg="white").pack(pady=10)
        tk.Button(self, text="Create Account", command=lambda: master.show_frame("SignupFrame")).pack()
        self.status = tk.Label(self, text="", fg="red", bg="#e9f7ef")
        self.status.pack(pady=8)

    def login(self):
        username = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()
        ok, res = check_credentials(username, password)
        if not ok:
            if res == "no_user":
                self.status.config(text="User not found")
            else:
                self.status.config(text="Wrong password")
            return
        self.master.current_user = username
        self.user_entry.delete(0, "end"); self.pass_entry.delete(0, "end")
        self.status.config(text="")
        self.master.show_frame("DashboardFrame")

class SignupFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text="Create Account", font=("Helvetica", 18), bg="#e9f7ef").pack(pady=10)
        frm = tk.Frame(self, bg="#e9f7ef"); frm.pack(pady=10)
        tk.Label(frm, text="Username:", bg="#e9f7ef").grid(row=0, column=0, sticky="e")
        tk.Label(frm, text="Password:", bg="#e9f7ef").grid(row=1, column=0, sticky="e")
        tk.Label(frm, text="Repeat Password:", bg="#e9f7ef").grid(row=2, column=0, sticky="e")
        self.u = tk.Entry(frm); self.u.grid(row=0, column=1)
        self.p = tk.Entry(frm, show="*"); self.p.grid(row=1, column=1)
        self.r = tk.Entry(frm, show="*"); self.r.grid(row=2, column=1)
        tk.Button(self, text="Create", command=self.create).pack(pady=8)
        tk.Button(self, text="Back to Login", command=lambda: master.show_frame("LoginFrame")).pack()

    def create(self):
        username = self.u.get().strip()
        p1 = self.p.get().strip(); p2 = self.r.get().strip()
        if not username or not p1:
            messagebox.showerror("Error", "Please provide username and password")
            return
        if p1 != p2:
            messagebox.showerror("Error", "Passwords do not match")
            return
        ok, addr_or_msg = create_user(username, p1)
        if not ok:
            messagebox.showerror("Error", addr_or_msg)
            return
        messagebox.showinfo("Created", f"Account created!\nWallet: {addr_or_msg}\nSeed balance: {INITIAL_BALANCE} {SYMBOL}")
        self.master.show_frame("LoginFrame")

class DashboardFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text="Dashboard", font=("Helvetica", 18), bg="#e9f7ef").pack(pady=8)
        self.info_lbl = tk.Label(self, text="", font=("Helvetica", 12), bg="#e9f7ef")
        self.info_lbl.pack(pady=6)
        btnfrm = tk.Frame(self, bg="#e9f7ef"); btnfrm.pack(pady=10)
        tk.Button(btnfrm, text="Send Coins", width=18, command=lambda: master.show_frame("SendFrame"), bg="#2e7d32", fg="white").grid(row=0, column=0, padx=6, pady=6)
        tk.Button(btnfrm, text="Mempool / Mine", width=18, command=lambda: master.show_frame("MempoolFrame"), bg="#2e7d32", fg="white").grid(row=0, column=1, padx=6)
        tk.Button(btnfrm, text="View Blockchain", width=18, command=lambda: master.show_frame("BlockchainFrame"), bg="#2e7d32", fg="white").grid(row=0, column=2, padx=6)
        tk.Button(btnfrm, text="Logout", width=12, command=self.logout).grid(row=0, column=3, padx=6)
        self.refresh_btn = tk.Button(self, text="Refresh", command=self.refresh, bg="#ffffff")
        self.refresh_btn.pack(pady=8)
        self.refresh()

    def refresh(self):
        user = self.master.current_user
        if not user:
            self.master.show_frame("LoginFrame"); return
        users = load_users()
        info = users[user]
        text = f"User: {user}\nWallet: {info['wallet']}\nBalance: {info['balance']:.4f} {SYMBOL}\n"
        self.info_lbl.config(text=text)

    def logout(self):
        self.master.current_user = None
        self.master.show_frame("LoginFrame")

class SendFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text="Send Coins", font=("Helvetica", 16), bg="#e9f7ef").pack(pady=8)
        frm = tk.Frame(self, bg="#e9f7ef"); frm.pack(pady=6)
        tk.Label(frm, text="Receiver Wallet:", bg="#e9f7ef").grid(row=0, column=0, sticky="e")
        tk.Label(frm, text="Amount:", bg="#e9f7ef").grid(row=1, column=0, sticky="e")
        self.to_entry = tk.Entry(frm, width=50); self.to_entry.grid(row=0, column=1)
        self.amount_entry = tk.Entry(frm); self.amount_entry.grid(row=1, column=1)
        tk.Button(self, text="Create Transaction", command=self.create_tx, bg="#2e7d32", fg="white").pack(pady=8)
        tk.Button(self, text="Back", command=lambda: master.show_frame("DashboardFrame")).pack()
        self.status = tk.Label(self, text="", fg="green", bg="#e9f7ef"); self.status.pack(pady=6)

    def create_tx(self):
        user = self.master.current_user
        if not user:
            messagebox.showerror("Error","Not logged in")
            return
        to_wallet = self.to_entry.get().strip()
        amount = self.amount_entry.get().strip()
        ok, res = create_transaction(user, to_wallet, amount)
        if ok:
            self.status.config(text=f"Transaction created and added to mempool (txid {res['txid']})")
            self.to_entry.delete(0, "end"); self.amount_entry.delete(0, "end")
        else:
            messagebox.showerror("Error", res)

class MempoolFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text="Mempool / Mining", font=("Helvetica", 16), bg="#e9f7ef").pack(pady=8)
        self.listbox = tk.Listbox(self, width=110, height=12)
        self.listbox.pack(pady=6)
        ctrl = tk.Frame(self, bg="#e9f7ef"); ctrl.pack(pady=6)
        tk.Label(ctrl, text="Enter serial numbers (space or comma separated, max 5):", bg="#e9f7ef").grid(row=0, column=0)
        self.serial_entry = tk.Entry(ctrl, width=40); self.serial_entry.grid(row=0, column=1, padx=6)
        tk.Button(ctrl, text="Refresh List", command=self.refresh_list, bg="#ffffff").grid(row=0, column=2, padx=6)
        tk.Button(ctrl, text="Start Mining Selected", command=self.start_mining, bg="#2e7d32", fg="white").grid(row=0, column=3, padx=6)
        tk.Button(ctrl, text="Back", command=lambda: master.show_frame("DashboardFrame")).grid(row=0, column=4, padx=6)
        self.progress = tk.Label(self, text="", bg="#e9f7ef")
        self.progress.pack(pady=6)
        self.refresh_list()

    def refresh_list(self):
        self.listbox.delete(0, "end")
        mempool = load_mempool()
        if not mempool:
            self.listbox.insert("end", "Mempool is empty")
            return
        for i, tx in enumerate(mempool, start=1):
            s = f"{i}. txid:{tx['txid']} | from:{tx['from_wallet']} -> to:{tx['to_wallet']} | amt:{tx['amount']} | fee:{tx.get('fee',TX_FEE)} | ts:{tx['timestamp']}"
            self.listbox.insert("end", s)

    def start_mining(self):
        txt = self.serial_entry.get().strip()
        if not txt:
            messagebox.showerror("Error", "Enter serial numbers")
            return
        if "," in txt:
            parts = [p.strip() for p in txt.split(",") if p.strip()]
        else:
            parts = [p.strip() for p in txt.split() if p.strip()]
        try:
            nums = [int(p) for p in parts]
        except:
            messagebox.showerror("Error", "Invalid serial numbers")
            return
        if len(nums) > MAX_TXS_PER_BLOCK:
            messagebox.showerror("Error", f"Max {MAX_TXS_PER_BLOCK} transactions per block")
            return
        self.progress.config(text="Preparing block and starting mining...")
        t = threading.Thread(target=self.mine_thread, args=(nums,))
        t.start()

    def mine_thread(self, nums):
        miner = self.master.current_user
        block, validated_txs = prepare_block(nums, miner)
        if not validated_txs:
            self._set_progress("No valid transactions selected (maybe invalid serial or insufficient funds).")
            return
        self._set_progress("Mining... (this may take a moment)")
        nonce = 0
        block_data_base = json_string({
            "index": block["index"],
            "transactions": block["transactions"],
            "previous_hash": block["previous_hash"],
            "timestamp": block["timestamp"],
            "miner": block["miner"]
        })
        while True:
            block["nonce"] = nonce
            block["hash"] = hashlib.sha256((block_data_base + str(nonce)).encode()).hexdigest()
            if block["hash"].startswith(POW_DIFFICULTY_PREFIX):
                break
            nonce += 1
            if nonce % 5000 == 0:
                self._set_progress(f"Mining... tried nonce {nonce} (hash {block['hash'][:8]}...)")
        reward = apply_block_and_reward(block, validated_txs, self.master.current_user)
        self._set_progress(f"Block mined! index {block['index']} hash {block['hash'][:12]}... Miner reward: {reward:.4f} {SYMBOL}")
        self.refresh_list()

    def _set_progress(self, text):
        self.progress.after(0, lambda: self.progress.config(text=text))

class BlockchainFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.configure(bg="#e9f7ef")
        tk.Label(self, text="Blockchain Explorer", font=("Helvetica", 16), bg="#e9f7ef").pack(pady=8)
        self.box = scrolledtext.ScrolledText(self, width=110, height=28)
        self.box.pack(pady=6)
        btnfrm = tk.Frame(self, bg="#e9f7ef"); btnfrm.pack(pady=6)
        tk.Button(btnfrm, text="Refresh", command=self.refresh, bg="#ffffff").grid(row=0, column=0, padx=6)
        tk.Button(btnfrm, text="Back", command=lambda: master.show_frame("DashboardFrame")).grid(row=0, column=1, padx=6)
        self.refresh()

    def refresh(self):
        self.box.delete("1.0", "end")
        chain = load_chain()
        for block in chain:
            self.box.insert("end", f"=== Block {block['index']} ===\n")
            self.box.insert("end", f"Timestamp: {block['timestamp']}\n")
            self.box.insert("end", f"PrevHash: {block['previous_hash']}\n")
            self.box.insert("end", f"Hash: {block['hash']}\n")
            self.box.insert("end", f"Nonce: {block['nonce']}\n")
            self.box.insert("end", f"Miner wallet: {block.get('miner')}\n")
            self.box.insert("end", "Transactions:\n")
            if block["transactions"]:
                for tx in block["transactions"]:
                    self.box.insert("end", f"  - {tx['txid']}: {tx['from_wallet']} -> {tx['to_wallet']} : {tx['amount']} (fee {tx.get('fee',TX_FEE)})\n")
            else:
                self.box.insert("end", "  (none)\n")
            self.box.insert("end", "\n")
        self.box.see("1.0")

# -----------------------
# Start app
# -----------------------
if __name__ == "__main__":
    load_users(); load_mempool(); load_chain()
    app = OmniMintApp()
    app.mainloop()
