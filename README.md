# OmniMintApp (NMC)

This Python program is a demo / skeleton GUI-based cryptocurrency emulator.  
It uses basic file handling for blockchain integration and for saving transaction and user status / stats.

This is not a full-scale replica of a real blockchain-based cryptocurrency.  
It contains the basic features of an actual cryptocurrency and follows the general flow of how real-world applications based on it work.

---

## Features
- Tkinter-based lightweight GUI
- User accounts with wallet addresses
- Persistent storage
- Uses binary (Pickle) and JSON-based file formats to track / record / store data
- Transaction initialization and mempool management
- Simplified PoW (Proof of Work)
- Block rewards and transaction fee simulation
- Genesis block creation

---

## Blockchain Design / Configurations
- Consensus: Proof of Work
- Difficulty: Hash must start with `00`
- Block Reward: 1.0 NMC
- Max transactions per block: 5
- Hashing: SHA-256

### Persistence
- Users: JSON
- Mempool: JSON
- Blockchain: Pickle

---

## Security Notice
- Passwords are stored in decrypted / plain-text format.  
  This was done purely for demo purposes.

The basic purpose of this program is to demonstrate blockchain and cryptocurrency concepts at a simplified level, not to integrate full security checks or real-world protections.  
These aspects may be explored later as learning progresses.

---

## Intended Use
This project is meant for:
- Learning blockchain internals
- Understanding PoW mining logic
- Experimenting with transactions and mempools
- GUI-based simulation of a cryptocurrency system

**NOT INTENDED FOR REAL-WORLD FINANCIAL USAGE.**

---

## How to Run

### Requirements
- Python 3.x (Recommended: 3.12+)
- No external libraries required

### Running the application
```bash
python OmniMintApp.py
```
OR
```bash
py OmniMintApp.py
```

- Or directly click and open the file in your shell/editor.

## About Me(Author):
- I am Nilay Kumar Shrivastava, an enthusiast young dev. I love exploring and learning new things related to coding and stuff. I started computing at 12 and became aware of something named programming by 14. By 16, I was already comfortable with basic languages and computer structures, how they work etc. Right now at 18, I have this and many other programs which I have created so far. Hope its good and presentable. Also, this is my first time writing a README, so bear with it inconsistencies or improper format. I'm still learning. 

Thankyou! 

