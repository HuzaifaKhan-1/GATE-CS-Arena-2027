"""Curated high-yield GATE CS short-notes knowledge base.

Each note item uses:
- fraction: float in [0.0, 0.96] representing relative position in a one-shot lecture
- topic_name: concise topic header
- category: 'formula' | 'trick' | 'remember' | 'trap' | 'comparison'
- title: crisp scannable card title
- highlight_formula: optional dedicated formula / 1-line shortcut box
- content: short bullet points using \n and inline $...$ KaTeX math
"""

from typing import Any, Dict, List


GATE_NOTES_KB: Dict[str, List[Dict[str, Any]]] = {
    "DBMS": [
        {
            "fraction": 0.02,
            "topic_name": "ER Model & Relational Mapping",
            "category": "remember",
            "title": "ER to Relational Table Conversion Rules",
            "highlight_formula": "1:N -> Merge FK to N-side | M:N -> Always Separate Table",
            "content": (
                "• **1:1** -> 2 tables if partial; **1 table** if one/both sides have total participation.\n"
                "• **1:N** -> Merge relationship into **N-side** table (minimum tables = 2).\n"
                "• **M:N** -> Separate table with PK = $(K_1, K_2)$ (minimum tables = 3).\n"
                "• **Weak Entity** -> Merge with identifying relationship into **1 table** (PK = Owner PK + Partial Key)."
            ),
        },
        {
            "fraction": 0.10,
            "topic_name": "Functional Dependencies & Closure",
            "category": "trick",
            "title": "Superkey & Candidate Key Count Shortcut",
            "highlight_formula": "Essential Attributes = Attributes NOT on RHS of any FD",
            "content": (
                "• Step 1: Find **Essential Set** $E$ (attributes missing from all RHS). Every CK **must** contain $E$.\n"
                "• Step 2: Compute $E^+$. If $E^+ = R$, then $E$ is the **only** Candidate Key!\n"
                "• **Superkey Count Trick**: If a single CK of size $k$ exists in $n$-attr relation: $\\#\\text{SK} = 2^{n-k}$.\n"
                "• For 2 disjoint CKs $K_1, K_2$: $|\\text{SK}| = 2^{n-|K_1|} + 2^{n-|K_2|} - 2^{n-|K_1 \\cup K_2|}$."
            ),
        },
        {
            "fraction": 0.18,
            "topic_name": "Normalization (1NF to BCNF)",
            "category": "formula",
            "title": "Normal Forms Instant Decision Rules",
            "highlight_formula": "2NF: No Partial Dep | 3NF: LHS=SK or RHS=Prime | BCNF: LHS=SK",
            "content": (
                "• **2NF**: No $X \\to A$ where $X \\subset \\text{CK}$ (proper subset) and $A$ is non-prime.\n"
                "• **3NF**: For every $X \\to A$, either $X$ is **Superkey** OR $A$ is **Prime**.\n"
                "• **BCNF**: For every non-trivial $X \\to A$, $X$ **must** be Superkey.\n"
                "• **All-Prime Trick**: If every attribute is prime, relation is guaranteed in **3NF** (maybe not BCNF)."
            ),
        },
        {
            "fraction": 0.25,
            "topic_name": "Decomposition Properties",
            "category": "trap",
            "title": "Lossless Join vs Dependency Preservation Trap",
            "highlight_formula": "Lossless Join: $(R_1 \\cap R_2)^+ \\supseteq R_1$ OR $(R_1 \\cap R_2)^+ \\supseteq R_2$",
            "content": (
                "• **3NF** ALWAYS guarantees **both** Lossless Join AND Dependency Preservation.\n"
                "• **BCNF** ALWAYS guarantees Lossless Join, but **NOT** always Dependency Preservation!\n"
                "• **2-Attr Trap**: Any 2-attribute relation $R(A,B)$ is **ALWAYS in BCNF**.\n"
                "• Lossy join creates **spurious tuples** on natural join (extra rows, never fewer)."
            ),
        },
        {
            "fraction": 0.34,
            "topic_name": "Relational Algebra & TRC",
            "category": "comparison",
            "title": "RA Operators vs SQL Equivalents",
            "highlight_formula": "$R \\div S = \\pi_X(R) - \\pi_X((\\pi_X(R) \\times S) - R)$",
            "content": (
                "• $\\sigma$ (Select) filters **rows**; $\\pi$ (Project) removes **columns + duplicates** (SQL `SELECT` keeps duplicates!).\n"
                "• **Division ($\\div$)** answers \"for ALL\" queries (e.g., students enrolled in ALL courses).\n"
                "• **Min/Max in Natural Join** ($R \\bowtie S$ with $|R|=m, |S|=n$): Min = $0$, Max = $m \\times n$ (if join attr is FK->PK, Max = $|\\text{FK table}|$)."
            ),
        },
        {
            "fraction": 0.45,
            "topic_name": "SQL Queries & Aggregation",
            "category": "trap",
            "title": "SQL NULL, GROUP BY & Subquery Traps",
            "highlight_formula": "COUNT(*) counts NULLs | COUNT(col) ignores NULLs | NULL = NULL -> UNKNOWN",
            "content": (
                "• `WHERE` runs **before** `GROUP BY`; `HAVING` filters groups **after** `GROUP BY`.\n"
                "• `SELECT` with `GROUP BY` can only have grouped columns or aggregate functions.\n"
                "• **`NOT IN` Trap**: If subquery returns even ONE `NULL`, `x NOT IN (1, 2, NULL)` evaluates to **UNKNOWN (0 rows)**! Use `NOT EXISTS` instead.\n"
                "• `EXISTS` returns `TRUE` even if subquery returns a row of all `NULL`s."
            ),
        },
        {
            "fraction": 0.58,
            "topic_name": "Transactions & Serializability",
            "category": "trick",
            "title": "Conflict Serializability & Precedence Graph",
            "highlight_formula": "Conflict Pair = Same Data Item + Diff Txn + At least 1 Write (RW, WR, WW)",
            "content": (
                "• Build Precedence Graph: edge $T_i \\to T_j$ if $T_i$ has conflicting op before $T_j$.\n"
                "• **Acyclic graph** $\\iff$ Conflict Serializable (Topological sort gives serial order!).\n"
                "• **View vs Conflict**: Every Conflict Serializable is View Serializable; reverse holds ONLY if **blind writes** exist.\n"
                "• **Cascadeless $\\subset$ Recoverable**: Read only **committed** data -> Cascadeless; Strict = neither read nor write uncommitted."
            ),
        },
        {
            "fraction": 0.72,
            "topic_name": "Concurrency Control (2PL & Timestamp)",
            "category": "comparison",
            "title": "2PL Variants & Deadlock Summary",
            "highlight_formula": "Strict 2PL = Conflict Serializable + Cascadeless + Recoverable",
            "content": (
                "• **Basic 2PL**: Conflict serializable, NOT deadlock-free, NOT cascadeless.\n"
                "• **Strict 2PL**: Holds **exclusive (X)** locks until commit/abort (cascadeless, deadlock possible).\n"
                "• **Rigorous 2PL**: Holds **both S & X** locks until commit.\n"
                "• **Thomas Write Rule**: Allows non-conflict-serializable schedules that are **View Serializable**."
            ),
        },
        {
            "fraction": 0.85,
            "topic_name": "Indexing, B-Trees & B+ Trees",
            "category": "formula",
            "title": "B-Tree & B+ Tree Order Formulas",
            "highlight_formula": "B-Tree: $p\\cdot P_b + (p-1)(K+P_r) \\le B$ | B+ Leaf: $p\\cdot (K+P_r) + P_b \\le B$",
            "content": (
                "• **B-Tree** internal & leaf nodes both store **record pointers ($P_r$)**.\n"
                "• **B+ Tree** internal nodes store ONLY keys + block pointers ($P_b$) -> **higher fanout, shorter height**!\n"
                "• Min keys in non-root internal node of order $p$: $\\lceil p/2 \\rceil - 1$.\n"
                "• **Min children**: $\\lceil p/2 \\rceil$ (root min = 2). **Dense Index**: 1 entry/record; **Sparse Index**: 1 entry/block."
            ),
        },
    ],

    "CN": [
        {
            "fraction": 0.03,
            "topic_name": "OSI / TCP-IP & Switching",
            "category": "remember",
            "title": "Layers, PDUs & Devices Cheat Sheet",
            "highlight_formula": "Phys(Bit) -> DLL(Frame) -> Net(Packet) -> Trans(Segment) -> App(Message)",
            "content": (
                "• **Hub/Repeater**: Physical (1 collision domain, 1 broadcast domain).\n"
                "• **Switch/Bridge**: DLL (Breaks collision domains per port, **1 broadcast domain**).\n"
                "• **Router**: Network (Breaks **both** collision & broadcast domains).\n"
                "• **Store-and-forward** switch/router: Total delay = $(k+1) \\cdot T_t + d \\cdot T_p$ for $k$ intermediate switches."
            ),
        },
        {
            "fraction": 0.14,
            "topic_name": "Transmission & Propagation Delay",
            "category": "formula",
            "title": "Core Delay & Bandwidth-Delay Product",
            "highlight_formula": "$T_t = L / B$ | $T_p = d / v$ | $a = T_p / T_t$ | $\\text{BDP} = B \\times RTT$",
            "content": (
                "• **Efficiency ($\\eta$)** Stop-and-Wait: $\\eta = \\frac{1}{1 + 2a}$ (with $T_{ack} \\approx 0$).\n"
                "• **Sliding Window ($W$)**: $\\eta = \\min\\left(1, \\frac{W}{1 + 2a}\\right)$.\n"
                "• **Optimal Window Size** for 100% link utilization: $W_{opt} = 1 + 2a = 1 + \\frac{2 \\cdot T_p}{T_t}$."
            ),
        },
        {
            "fraction": 0.26,
            "topic_name": "Error Detection & CRC",
            "category": "trick",
            "title": "Hamming Distance & CRC Shortcut",
            "highlight_formula": "Detect $d$ errors: $d_{min} \\ge d+1$ | Correct $t$ errors: $d_{min} \\ge 2t+1$",
            "content": (
                "• **CRC**: Generator $G(x)$ of degree $r$ appends $r$ zeros to message, divides modulo-2 (XOR).\n"
                "• If $G(x)$ has $(x+1)$ as factor (even # of 1s), it detects **ALL odd-bit errors**!\n"
                "• If $G(x)$ has $\\ge 2$ terms with $x^0$ term = 1, detects **all single-bit** & **burst errors $\\le r$**.\n"
                "• **Parity bit**: $2^r \\ge m + r + 1$ for Hamming single-error correction."
            ),
        },
        {
            "fraction": 0.38,
            "topic_name": "MAC Protocols & Ethernet",
            "category": "formula",
            "title": "ALOHA, CSMA/CD & Ethernet Frame Limits",
            "highlight_formula": "Pure ALOHA: $18.4\\%$, Slotted: $36.8\\%$ | CSMA/CD: $T_t \\ge 2T_p$ ($L_{min} = 2 T_p B$)",
            "content": (
                "• **Pure ALOHA**: $S = G e^{-2G}$ (max $1/2e$ at $G=0.5$); **Slotted**: $S = G e^{-G}$ (max $1/e$ at $G=1$).\n"
                "• **CSMA/CD Efficiency**: $\\eta = \\frac{1}{1 + 6.44 a}$ (with $a = T_p / T_t$).\n"
                "• **Ethernet Min Frame**: 64 bytes (for 10 Mbps, 2.5 km); **Max Frame**: 1518 bytes.\n"
                "• **Exponential Backoff**: After $k$ collisions ($k \\le 10$), wait random $r \\in [0, 2^k - 1]$ slots."
            ),
        },
        {
            "fraction": 0.50,
            "topic_name": "Sliding Window Protocols",
            "category": "comparison",
            "title": "Stop&Wait vs Go-Back-N vs Selective Repeat",
            "highlight_formula": "GBN: $W_S \\le 2^n - 1, W_R = 1$ | SR: $W_S = W_R \\le 2^{n-1}$",
            "content": (
                "• **Min Sequence Bits ($n$)**: Stop&Wait: 1 bit; GBN: $\\lceil \\log_2(W_S+1) \\rceil$; SR: $\\lceil \\log_2(2W) \\rceil$.\n"
                "• **Wrap-Around Time**: Sequence numbers must not repeat within $2 \\cdot \\text{MSL}$ (TCP).\n"
                "• **GBN Trap**: Receiver discards out-of-order frames; **SR** buffers them."
            ),
        },
        {
            "fraction": 0.62,
            "topic_name": "IPv4, Subnetting, CIDR & Fragmentation",
            "category": "trick",
            "title": "IPv4 Fragmentation & CIDR Supernetting Tricks",
            "highlight_formula": "Payload per frag = $\\lfloor (\\text{MTU} - 20)/8 \\rfloor \\times 8$ | Offset = ByteStart / 8",
            "content": (
                "• **Fragmentation Trap**: Every fragment payload (except last) **MUST be a multiple of 8 bytes**!\n"
                "• **Offset field** (13 bits) counts in **8-byte units**; **MF=1** for all fragments except last (`MF=0`).\n"
                "• **Classful Ranges**: A `0-127`, B `128-191`, C `192-223`, D `224-239` (Multicast), E `240-255`.\n"
                "• **CIDR Aggregation Trick**: $k$ contiguous `/n` blocks merge into `/(n - log2 k)` ONLY if the starting block is divisible by $k$!"
            ),
        },
        {
            "fraction": 0.74,
            "topic_name": "Routing Protocols & NAT",
            "category": "trap",
            "title": "Distance Vector vs Link State Traps",
            "highlight_formula": "DVR (Bellman-Ford): Count-to-Infinity | LSR (Dijkstra): $O(E \\log V)$",
            "content": (
                "• **RIP** uses Distance Vector (UDP port 520, hop limit = 15, 16 = $\\infty$).\n"
                "• **OSPF** uses Link State (flooding + Dijkstra, runs directly over IP).\n"
                "• **BGP** uses Path Vector (TCP port 179, loop-free via AS-PATH).\n"
                "• **NAT** modifies IP + Port (breaks end-to-end IPsec/ICMP checksums)."
            ),
        },
        {
            "fraction": 0.86,
            "topic_name": "TCP Flow, Congestion Control & App Layer",
            "category": "formula",
            "title": "TCP Congestion Window & Port Numbers",
            "highlight_formula": "$W_{eff} = \\min(\\text{cwnd}, \\text{rwnd})$ | Slow Start: $\\times 2$ per RTT | AIMD: $+1$ MSS/RTT",
            "content": (
                "• **Timeout**: `ssthresh = cwnd / 2`, `cwnd = 1 MSS` (Slow Start).\n"
                "• **3 Duplicate ACKs** (Fast Retransmit/Recovery): `ssthresh = cwnd / 2`, `cwnd = ssthresh` (TCP Reno).\n"
                "• **SYN/FIN Trap**: SYN and FIN each consume **1 sequence number**, pure ACK consumes **0**.\n"
                "• **Must-Know Ports**: FTP(20,21), SSH(22), SMTP(25), DNS(53), HTTP(80), POP3(110), HTTPS(443)."
            ),
        },
    ],

    "EM_DISCRETE": [
        {
            "fraction": 0.04,
            "topic_name": "Propositional & First-Order Logic",
            "category": "formula",
            "title": "Logical Equivalences & Quantifier Negation",
            "highlight_formula": "$P \\to Q \\equiv \\neg P \\lor Q \\equiv \\neg Q \\to \\neg P$ | $\\neg(\\forall x\\, P(x)) \\equiv \\exists x\\, \\neg P(x)$",
            "content": (
                "• **Implication Trap**: $P \\to Q$ is FALSE **only** when $P=T, Q=F$.\n"
                "• **Converse** ($Q \\to P$) & **Inverse** ($\\neg P \\to \\neg Q$) are NOT equivalent to $P \\to Q$; **Contrapositive** ($\\neg Q \\to \\neg P$) IS!\n"
                "• **Quantifier Order**: $\\exists x \\forall y\\, P(x,y) \\implies \\forall y \\exists x\\, P(x,y)$ (converse is FALSE)."
            ),
        },
        {
            "fraction": 0.18,
            "topic_name": "Sets, Relations & Equivalence Classes",
            "category": "trick",
            "title": "Counting Relations on a Set of Size $n$",
            "highlight_formula": "Reflexive: $2^{n^2-n}$ | Symmetric: $2^{n(n+1)/2}$ | Antisymmetric: $2^n \\cdot 3^{n(n-1)/2}$",
            "content": (
                "• **Total relations**: $2^{n^2}$; **Irreflexive**: $2^{n^2-n}$.\n"
                "• **Both Refl & Symm**: $2^{n(n-1)/2}$.\n"
                "• **Equivalence relations** on $n$ elements = **Bell Number $B_n$** ($B_1=1, B_2=2, B_3=5, B_4=15, B_5=52$).\n"
                "• **Asymmetric** = Irreflexive + Antisymmetric = $3^{n(n-1)/2}$."
            ),
        },
        {
            "fraction": 0.34,
            "topic_name": "Posets, Hasse Diagrams & Lattices",
            "category": "remember",
            "title": "Lattice & Boolean Algebra Shortcuts",
            "highlight_formula": "Boolean Algebra exists ONLY of size $2^k$ ($k \\ge 1$)! Atoms = $k$",
            "content": (
                "• **Poset** = Reflexive + Antisymmetric + Transitive.\n"
                "• **Lattice**: Every pair $(a,b)$ has BOTH **LUB** (join $\\lor$) and **GLB** (meet $\\land$).\n"
                "• **Complemented & Distributive Lattice = Boolean Algebra**.\n"
                "• **Divisibility Lattice $(D_n, |)$**: Boolean Algebra $\\iff n$ is **square-free** (product of distinct primes)."
            ),
        },
        {
            "fraction": 0.50,
            "topic_name": "Functions & Pigeonhole Principle",
            "category": "formula",
            "title": "Function Counting Formulas ($|A|=m, |B|=n$)",
            "highlight_formula": "Total: $n^m$ | 1-1: $P(n,m)$ | Onto: $\\sum_{k=0}^n (-1)^k \\binom{n}{k}(n-k)^m$",
            "content": (
                "• **Bijective** ($m=n$): $n!$ functions.\n"
                "• **PHP**: With $N$ items in $k$ boxes, at least one box has $\\ge \\lceil N/k \\rceil$ items.\n"
                "• **Onto for $n=2$**: $2^m - 2$ (quick 1-second check!)."
            ),
        },
        {
            "fraction": 0.66,
            "topic_name": "Combinatorics & Generating Functions",
            "category": "trick",
            "title": "Stars & Bars + Derangement Tricks",
            "highlight_formula": "$x_1 + \\dots + x_r = n$ ($x_i \\ge 0$): $\\binom{n+r-1}{r-1}$ | ($x_i \\ge 1$): $\\binom{n-1}{r-1}$",
            "content": (
                "• **Derangements $D_n$**: $D_1=0, D_2=1, D_3=2, D_4=9, D_5=44$ ($D_n \\approx \\lfloor n!/e + 0.5 \\rfloor$).\n"
                "• **Catalan Number** $C_n = \\frac{1}{n+1}\\binom{2n}{n}$ ($1, 1, 2, 5, 14, 42$) -> BSTs, valid parentheses, triangulations.\n"
                "• **Key GF**: $\\frac{1}{(1-x)^k} = \\sum_{n=0}^\\infty \\binom{n+k-1}{k-1} x^n$."
            ),
        },
        {
            "fraction": 0.80,
            "topic_name": "Group Theory & Lagrange's Theorem",
            "category": "remember",
            "title": "Groups, Subgroups & Cyclic Properties",
            "highlight_formula": "$|H|$ divides $|G|$ (Lagrange) | Every group of prime order $p$ is Cyclic & Abelian",
            "content": (
                "• **Abelian** $\\iff (ab)^2 = a^2 b^2$ $\\iff$ every element is its own inverse ($a^2 = e$ implies Abelian!).\n"
                "• **Generators** of $(\\mathbb{Z}_n, +)$ = $\\phi(n)$ (Euler totient: $\\phi(p^k) = p^k - p^{k-1}$).\n"
                "• **Order 4 groups**: Either $\\mathbb{Z}_4$ (cyclic) or $V_4$ (Klein-4, non-cyclic Abelian). Smallest non-Abelian group = $S_3$ (order 6)."
            ),
        },
        {
            "fraction": 0.90,
            "topic_name": "Graph Theory",
            "category": "formula",
            "title": "Euler, Planar & Coloring Formulas",
            "highlight_formula": "Planar: $v - e + f = 2$ and $e \\le 3v - 6$ ($e \\le 2v - 4$ if triangle-free)",
            "content": (
                "• **Handshaking**: $\\sum \\deg(v) = 2e$ -> Number of odd-degree vertices is ALWAYS **even**.\n"
                "• **Eulerian Circuit**: Connected + **all** vertices have even degree; **Euler Path**: 0 or 2 odd-degree vertices.\n"
                "• **Bipartite** $\\iff$ **NO odd-length cycles** (2-colorable).\n"
                "• **Chromatic Number**: Tree $= 2$, Even cycle $= 2$, Odd cycle $= 3$, $K_n = n$, Planar $\\le 4$."
            ),
        },
    ],

    "EM_LINEAR_ALGEBRA": [
        {
            "fraction": 0.05,
            "topic_name": "Matrices, Rank & Determinants",
            "category": "formula",
            "title": "Rank & Determinant Core Identities",
            "highlight_formula": "$\\text{rank}(AB) \\le \\min(\\text{rank}(A), \\text{rank}(B))$ | $\\text{rank}(A) = \\text{rank}(A^T A)$",
            "content": (
                "• **Nullity + Rank** ($A_{m \\times n}$): $\\text{rank}(A) + \\text{nullity}(A) = n$.\n"
                "• $|kA_{n\\times n}| = k^n |A|$; $|\\text{adj}(A)| = |A|^{n-1}$; $|A^{-1}| = 1/|A|$.\n"
                "• **Rank-1 Matrix** $A = uv^T$: $\\text{rank}(A) = 1$, non-zero eigenvalue $= v^T u = \\text{trace}(A)$, other $(n-1)$ eigenvalues $= 0$!"
            ),
        },
        {
            "fraction": 0.35,
            "topic_name": "System of Linear Equations ($AX = B$)",
            "category": "trick",
            "title": "Consistency & Solution Count 3-Second Check",
            "highlight_formula": "$\\text{rank}(A) = \\text{rank}([A|B]) = n \\implies$ Unique | $< n \\implies \\infty$ solutions",
            "content": (
                "• **Inconsistent** (No solution): $\\text{rank}(A) < \\text{rank}([A|B])$.\n"
                "• **Homogeneous $AX=0$**: ALWAYS consistent! Non-trivial solution exists $\\iff \\text{rank}(A) < n$ (for square $A$: $|A|=0$).\n"
                "• Number of linearly independent solutions to $AX=0$ is $n - \\text{rank}(A)$."
            ),
        },
        {
            "fraction": 0.68,
            "topic_name": "Eigenvalues, Eigenvectors & Cayley-Hamilton",
            "category": "trick",
            "title": "Eigenvalue Shortcut Tricks (Most Tested!)",
            "highlight_formula": "$\\sum \\lambda_i = \\text{Trace}(A)$ | $\\prod \\lambda_i = \\det(A)$",
            "content": (
                "• If $A$ has eigenvalue $\\lambda$, then: $A^k \\to \\lambda^k$; $A^{-1} \\to 1/\\lambda$; $A + cI \\to \\lambda + c$; $\\text{adj}(A) \\to |A|/\\lambda$.\n"
                "• **Row-Sum Trick**: If every row of $A$ sums to $k$, then **$k$ is an eigenvalue** with eigenvector $[1,1,\\dots,1]^T$!\n"
                "• **Real Symmetric / Hermitian**: All eigenvalues are **real**; eigenvectors of distinct $\\lambda$ are **orthogonal**.\n"
                "• **Diagonalizable**: $\\iff$ AM = GM for every eigenvalue (distinct eigenvalues $\\implies$ always diagonalizable)."
            ),
        },
    ],

    "EM_CALCULUS": [
        {
            "fraction": 0.05,
            "topic_name": "Limits & L'Hospital's Rule",
            "category": "formula",
            "title": "Standard Limits Cheat Sheet",
            "highlight_formula": "$\\lim_{x\\to 0} \\frac{\\sin x}{x} = 1$ | $\\lim_{x\\to\\infty}(1+\\frac{a}{x})^x = e^a$ | $\\lim_{x\\to 0}(1+x)^{1/x}=e$",
            "content": (
                "• $1^\\infty$ form shortcut: $\\lim f(x)^{g(x)} = e^{\\lim (f(x)-1)g(x)}$.\n"
                "• L'Hospital applies ONLY to $0/0$ and $\\infty/\\infty$ forms.\n"
                "• **Continuity**: $\\lim_{x\\to a^-} f(x) = \\lim_{x\\to a^+} f(x) = f(a)$; Differentiable $\\implies$ Continuous (converse false, e.g. $|x|$)."
            ),
        },
        {
            "fraction": 0.45,
            "topic_name": "Mean Value Theorems & Maxima/Minima",
            "category": "remember",
            "title": "Rolle's, Lagrange MVT & Extrema",
            "highlight_formula": "LMVT: $f'(c) = \\frac{f(b)-f(a)}{b-a}$ | Local Min: $f'(c)=0, f''(c)>0$",
            "content": (
                "• **Rolle's**: $f$ continuous on $[a,b]$, diff on $(a,b)$, $f(a)=f(b) \\implies \\exists c: f'(c)=0$.\n"
                "• **Inflection point**: $f''(c)=0$ and sign of $f''$ changes.\n"
                "• Check endpoints too when finding **global** max/min on closed interval $[a,b]$!"
            ),
        },
        {
            "fraction": 0.78,
            "topic_name": "Definite Integrals",
            "category": "trick",
            "title": "King's Property & Even/Odd Integration Tricks",
            "highlight_formula": "$\\int_{-a}^{a} f(x)\\,dx = 0$ (odd) or $2\\int_0^a f(x)\\,dx$ (even)",
            "content": (
                "• **King's Property**: $\\int_a^b f(x)\\,dx = \\int_a^b f(a+b-x)\\,dx$ (add original + transformed!).\n"
                "• **Leibniz Rule**: $\\frac{d}{dx}\\int_{u(x)}^{v(x)} f(t)\\,dt = f(v(x))v'(x) - f(u(x))u'(x)$."
            ),
        },
    ],

    "EM_PROBABILITY": [
        {
            "fraction": 0.05,
            "topic_name": "Conditional Probability & Bayes Theorem",
            "category": "formula",
            "title": "Total Probability & Bayes Rule",
            "highlight_formula": "$P(A|B) = \\frac{P(A \\cap B)}{P(B)}$ | $P(A \\cup B) = P(A)+P(B)-P(A\\cap B)$",
            "content": (
                "• **Independent Events**: $P(A \\cap B) = P(A)P(B)$ (NOT mutually exclusive!).\n"
                "• **Disjoint Trap**: Mutually exclusive events with $P>0$ are **NEVER independent**!\n"
                "• **Bayes**: $P(E_i|A) = \\frac{P(E_i)P(A|E_i)}{\\sum_j P(E_j)P(A|E_j)}$."
            ),
        },
        {
            "fraction": 0.40,
            "topic_name": "Expectation, Variance & Covariance",
            "category": "trick",
            "title": "Linearity of Expectation (Even When Dependent!)",
            "highlight_formula": "$E[aX+bY] = aE[X]+bE[Y]$ ALWAYS! | $\\text{Var}(X) = E[X^2]-(E[X])^2$",
            "content": (
                "• **Variance Scaling**: $\\text{Var}(aX+b) = a^2\\text{Var}(X)$ (constant shift $b$ has ZERO effect!).\n"
                "• If independent: $\\text{Var}(X \\pm Y) = \\text{Var}(X) + \\text{Var}(Y)$ (**always PLUS**!).\n"
                "• **Expected trials** for 1st success (prob $p$): $E[X] = 1/p$ (Geometric)."
            ),
        },
        {
            "fraction": 0.72,
            "topic_name": "Standard Distributions",
            "category": "comparison",
            "title": "GATE Probability Distributions Mean & Variance",
            "highlight_formula": "Binomial: $(np, npq)$ | Poisson: $(\\lambda, \\lambda)$ | Exp: $(1/\\lambda, 1/\\lambda^2)$",
            "content": (
                "• **Uniform $[a,b]$**: Mean $= \\frac{a+b}{2}$, Var $= \\frac{(b-a)^2}{12}$.\n"
                "• **Exponential** & **Geometric** are the ONLY **memoryless** continuous & discrete distributions.\n"
                "• **Normal $N(\\mu,\\sigma^2)$**: 68.2% within $\\pm 1\\sigma$, 95.4% within $\\pm 2\\sigma$, 99.7% within $\\pm 3\\sigma$."
            ),
        },
    ],

    "OS": [
        {
            "fraction": 0.03,
            "topic_name": "Processes, Threads & System Calls",
            "category": "trick",
            "title": "`fork()` Process Count Formula",
            "highlight_formula": "$n$ sequential `fork()` calls $\\implies 2^n$ total processes ($2^n - 1$ children)",
            "content": (
                "• `fork()` returns `0` to **child**, `> 0` (child PID) to **parent**, `-1` on error.\n"
                "• **Shared by Threads**: Code, Data, Heap, Open Files. **Per-Thread Private**: Registers, PC, Stack.\n"
                "• **Kernel vs User Threads**: Blocking syscall in User-level threads blocks **entire process**."
            ),
        },
        {
            "fraction": 0.16,
            "topic_name": "CPU Scheduling",
            "category": "formula",
            "title": "Scheduling Metrics & Starvation Summary",
            "highlight_formula": "$\\text{TAT} = \\text{CT} - \\text{AT}$ | $\\text{WT} = \\text{TAT} - \\text{BT}$ | $\\text{RT} = \\text{FirstRun} - \\text{AT}$",
            "content": (
                "• **SRTF (Preemptive SJF)** gives **minimum average waiting time** (optimal!).\n"
                "• **Convoy Effect**: Long CPU burst ahead of short ones in FCFS.\n"
                "• **Starvation Possible**: SJF, SRTF, Priority (fixed by **Aging**). **No Starvation**: FCFS, Round Robin."
            ),
        },
        {
            "fraction": 0.30,
            "topic_name": "Process Synchronization & Semaphores",
            "category": "remember",
            "title": "Critical Section & Counting Semaphore Rules",
            "highlight_formula": "CS Requirements: Mutual Exclusion + Progress + Bounded Waiting",
            "content": (
                "• **Peterson's Solution** satisfies all 3 CS conditions for 2 processes (uses busy waiting).\n"
                "• **Counting Semaphore** initialized to $K$: After $P$ wait ops and $V$ signal ops, $S = K - P + V$.\n"
                "• If $S < 0$, $|S|$ processes are currently **blocked** in waiting queue.\n"
                "• **Priority Inversion**: Fixed via Priority Inheritance."
            ),
        },
        {
            "fraction": 0.45,
            "topic_name": "Deadlocks & Banker's Algorithm",
            "category": "trick",
            "title": "Minimum Resources for Deadlock-Free Guarantee",
            "highlight_formula": "$R_{min} = \\sum_{i=1}^{n} (M_i - 1) + 1$ (for $n$ processes needing $M_i$ max)",
            "content": (
                "• **Coffman 4 Necessary Conditions**: Mutual Exclusion, Hold & Wait, No Preemption, Circular Wait.\n"
                "• **Single instance** per resource type: Cycle in RAG $\\iff$ Deadlock.\n"
                "• **Multi-instance**: Cycle in RAG is **necessary, NOT sufficient** for deadlock (use Banker's!)."
            ),
        },
        {
            "fraction": 0.60,
            "topic_name": "Paging & Virtual Memory",
            "category": "formula",
            "title": "Address Translation, TLB & Multi-Level Paging",
            "highlight_formula": "$\\text{EMAT} = h(c + m) + (1-h)(c + 2m)$ (1-level) | $\\text{PageSize} = 2^{\\text{offset}}$",
            "content": (
                "• **Logical Addr** = `(Page # p, Offset d)`; **Physical Addr** = `(Frame # f, Offset d)`.\n"
                "• **Page Table Size** = $(\\text{No. of pages}) \\times (\\text{PTE size})$.\n"
                "• **Optimal Multi-level Page Size**: $P = \\sqrt{2 \\cdot \\text{ProcessSize} \\cdot \\text{PTE}}$ (balances internal frag & PT overhead).\n"
                "• **Page Fault EMAT**: $(1-p) \\cdot m + p \\cdot \\text{PF\\_ServiceTime}$."
            ),
        },
        {
            "fraction": 0.74,
            "topic_name": "Page Replacement & Thrashing",
            "category": "trap",
            "title": "Belady's Anomaly & Stack Algorithms",
            "highlight_formula": "FIFO suffers Belady's Anomaly | LRU & Optimal are Stack Algos (NEVER suffer!)",
            "content": (
                "• **Belady's Anomaly**: Increasing frames can **increase** page faults in **FIFO** and Random.\n"
                "• **Optimal**: Lowest page faults (not implementable). **LRU** approximates Optimal.\n"
                "• **Thrashing**: High paging activity, low CPU utilization -> fixed via **Working Set Model**."
            ),
        },
        {
            "fraction": 0.88,
            "topic_name": "Disk Scheduling & Unix Inodes",
            "category": "formula",
            "title": "Unix Inode Max File Size Shortcut",
            "highlight_formula": "Max File = $(D + \\frac{B}{P} + (\\frac{B}{P})^2 + (\\frac{B}{P})^3) \\times B$",
            "content": (
                "• Here $D$ = direct pointers (usually 10 or 12), $B$ = block size, $P$ = block pointer size.\n"
                "• **Disk Access Time**: $\\text{Seek} + \\text{Avg Rotational Latency } (\\frac{1}{2} \\text{ rotation}) + \\text{Transfer Time}$.\n"
                "• **SCAN vs C-SCAN**: C-SCAN gives uniform wait time (returns to 0 without servicing on return)."
            ),
        },
    ],

    "PDS": [
        {
            "fraction": 0.04,
            "topic_name": "Arrays & Pointer Arithmetic",
            "category": "formula",
            "title": "2D Array Row-Major vs Column-Major Address",
            "highlight_formula": "Row-Major: $B + [i\\cdot C + j]\\cdot s$ | Col-Major: $B + [j\\cdot R + i]\\cdot s$",
            "content": (
                "• For 0-based `A[R][C]` with element size $s$: `A[i][j]` is `*( *(A + i) + j )`.\n"
                "• **C Array Decay Trap**: `sizeof(arr)` gives full array bytes inside scope, **pointer size (4/8)** when passed to a function!"
            ),
        },
        {
            "fraction": 0.16,
            "topic_name": "Recursion & Master-Style Recurrences",
            "category": "remember",
            "title": "Recursion Stack & Tail Call Rules",
            "highlight_formula": "Recursion uses Call Stack ($O(\\text{depth})$ space); Tail Recursion optimizes to $O(1)$",
            "content": (
                "• **Static variables** in recursion have ONE shared copy across all calls (remember when tracing!).\n"
                "• **Tower of Hanoi** for $n$ disks: $2^n - 1$ moves."
            ),
        },
        {
            "fraction": 0.28,
            "topic_name": "Stacks, Queues & Expressions",
            "category": "trick",
            "title": "Infix/Postfix/Prefix & Stack Permutations",
            "highlight_formula": "Valid Stack Permutations of $n$ items = Catalan $C_n = \\frac{1}{n+1}\\binom{2n}{n}$",
            "content": (
                "• **Circular Queue** of size $N$: Full when `(rear + 1) % N == front` (holds $N-1$ items).\n"
                "• **Postfix Eval**: Scan L->R; on operator, pop $b$ then $a$, push $a\\,\\text{op}\\,b$ (**order matters for `-`, `/`!**).\n"
                "• **Prefix Eval**: Scan **R->L**; pop $a$ then $b$, push $a\\,\\text{op}\\,b$."
            ),
        },
        {
            "fraction": 0.44,
            "topic_name": "Linked Lists",
            "category": "trap",
            "title": "Singly, Doubly & Circular List Complexities",
            "highlight_formula": "Delete last node in Singly LL = $O(n)$ | Insert/Delete at head = $O(1)$",
            "content": (
                "• With ONLY `head` pointer: Singly LL insert at end = $O(n)$, delete at end = $O(n)$.\n"
                "• With `tail` pointer in **Circular Singly LL**: Insert at front AND back = **$O(1)$** (delete last is still $O(n)$!).\n"
                "• **Cycle Detection** (Floyd's Slow/Fast): $O(n)$ time, **$O(1)$** space."
            ),
        },
        {
            "fraction": 0.60,
            "topic_name": "Trees, BSTs & AVL Trees",
            "category": "formula",
            "title": "Binary Tree & AVL Exact Formulas",
            "highlight_formula": "Full/Strict BT: $L = I + 1$ | Max nodes height $h$: $2^{h+1}-1$ | Min AVL nodes $N(h) = N(h-1)+N(h-2)+1$",
            "content": (
                "• **Unique Binary Tree** requires **Inorder + Preorder** OR **Inorder + Postorder** (Pre+Post is NOT unique unless full BT!).\n"
                "• **BST Inorder** always yields elements in **sorted ascending order**.\n"
                "• **AVL Min Nodes**: $N(0)=1, N(1)=2, N(2)=4, N(3)=7, N(4)=12, N(5)=20$ ($N(h) = F_{h+3}-1$).\n"
                "• AVL Insert: Max **1** rotation (LL/RR/LR/RL); Delete: Max $O(\\log n)$ rotations."
            ),
        },
        {
            "fraction": 0.78,
            "topic_name": "Binary Heaps",
            "category": "trick",
            "title": "Heapify $O(n)$ & Array Indexing Tricks",
            "highlight_formula": "Build Heap = $O(n)$! | Leaves = $\\lceil n/2 \\rceil$ | Parent = $\\lfloor (i-1)/2 \\rfloor$ (0-idx)",
            "content": (
                "• **0-indexed**: Left $= 2i+1$, Right $= 2i+2$. **1-indexed**: Left $= 2i$, Right $= 2i+1$.\n"
                "• **Min-Heap** max element lies in one of the **leaves** (find in $O(n)$).\n"
                "• **Insert / Extract-Min**: $O(\\log n)$; **Decrease-Key**: $O(\\log n)$."
            ),
        },
        {
            "fraction": 0.90,
            "topic_name": "Graph Representations",
            "category": "comparison",
            "title": "Adjacency Matrix vs Adjacency List",
            "highlight_formula": "Matrix: $O(V^2)$ space | List: $O(V+E)$ space",
            "content": (
                "• Edge existence check: Matrix $O(1)$, List $O(\\deg(v))$.\n"
                "• BFS/DFS with Matrix = $O(V^2)$; with List = **$O(V+E)$**."
            ),
        },
    ],

    "PDS_C": [
        {
            "fraction": 0.05,
            "topic_name": "C Storage Classes & Scope",
            "category": "comparison",
            "title": "auto, static, extern & register",
            "highlight_formula": "static retains value across calls; default init = 0 | auto = garbage",
            "content": (
                "• **`static` local**: Scope = block, Lifetime = entire program.\n"
                "• **`static` global**: Restricts linkage to **same file**.\n"
                "• **`register`**: Cannot apply `&` (address-of) operator in C!"
            ),
        },
        {
            "fraction": 0.40,
            "topic_name": "Pointers, Precedence & Strings",
            "category": "trick",
            "title": "Spiral / Right-Left Rule & Precedence Traps",
            "highlight_formula": "`*p++` increments pointer `p`, returns `*p` | `(*p)++` increments value at `p`",
            "content": (
                "• **Precedence**: `[]`, `()`, `->`, `.` (L->R) **>** `*`, `++` prefix, `&` (R->L).\n"
                "• `int (*p)[5]` = pointer to array of 5 ints; `int *p[5]` = array of 5 int pointers.\n"
                "• **String Literal Trap**: `char *s = \"abc\";` is read-only; `char s[] = \"abc\";` is mutable on stack (`sizeof=4`)."
            ),
        },
        {
            "fraction": 0.75,
            "topic_name": "Parameter Passing & Undefined Behavior",
            "category": "trap",
            "title": "Call by Value vs Reference & Evaluation Order",
            "highlight_formula": "C is ALWAYS Call-by-Value (simulates ref via pointers)",
            "content": (
                "• **Sequence Point Trap**: `i = i++ + ++i;` is **Undefined Behavior** in C.\n"
                "• Short-circuiting: `&&` and `||` evaluate L->R and **stop early** (right side may not execute!).\n"
                "• Returning pointer to a local non-static variable = **Dangling Pointer**!"
            ),
        },
    ],

    "DL": [
        {
            "fraction": 0.04,
            "topic_name": "Number Systems & Complements",
            "category": "trick",
            "title": "2's Complement 2-Second Trick & Ranges",
            "highlight_formula": "2's Comp Range ($n$ bits): $-2^{n-1}$ to $+(2^{n-1}-1)$ | Keep up to rightmost 1, flip left!",
            "content": (
                "• **Overflow Rule** in signed addition: Occurs iff **Carry-in to MSB $\\neq$ Carry-out of MSB** (or same sign inputs give opposite sign output).\n"
                "• **Base Conversion**: Group **3 bits** for Octal, **4 bits** for Hex.\n"
                "• **Self-Dual Functions** of $n$ vars: $2^{2^{n-1}}$."
            ),
        },
        {
            "fraction": 0.20,
            "topic_name": "IEEE 754 Floating Point",
            "category": "formula",
            "title": "IEEE 754 Single & Double Precision",
            "highlight_formula": "Value = $(-1)^S \\times (1.M) \\times 2^{E - \\text{Bias}}$ | Single(32b): $1+8+23$, Bias $= 127$",
            "content": (
                "• **Double (64-bit)**: 1 Sign + 11 Exp + 52 Mantissa, Bias $= 1023$.\n"
                "• $E=0, M=0 \\implies \\pm 0$; $E=0, M\\neq 0 \\implies$ Denormal; $E=\\text{all } 1\\text{s}, M=0 \\implies \\pm\\infty$; $M\\neq 0 \\implies \\text{NaN}$."
            ),
        },
        {
            "fraction": 0.36,
            "topic_name": "Boolean Algebra & K-Maps",
            "category": "remember",
            "title": "NAND/NOR Universality & Minimization",
            "highlight_formula": "Total $n$-var Boolean functions = $2^{2^n}$ | Neutral = $0/1$ | Consensus: $XY + X'Z + YZ = XY + X'Z$",
            "content": (
                "• **XOR Gate**: $A \\oplus A = 0, A \\oplus 0 = A, A \\oplus 1 = A'$ (odd-1 detector!).\n"
                "• **K-Map**: Essential Prime Implicant (EPI) covers at least one minterm NOT covered by any other PI.\n"
                "• **Min NAND gates**: NOT=1, AND=2, OR=3, XOR=4, XNOR=5."
            ),
        },
        {
            "fraction": 0.56,
            "topic_name": "Combinational Circuits (MUX, Adders)",
            "category": "trick",
            "title": "MUX Universal Implementation Trick",
            "highlight_formula": "$2^n:1$ MUX implements ANY $(n+1)$-variable Boolean function directly!",
            "content": (
                "• **Carry Look-Ahead Adder**: $G_i = A_i B_i$, $P_i = A_i \\oplus B_i$, $C_{i+1} = G_i + P_i C_i$ (constant 2-gate delay for $C_i$!).\n"
                "• **Half Adder**: $S = A \\oplus B, C = AB$; **Full Adder**: $S = A\\oplus B\\oplus C_{in}, C_{out} = AB + C_{in}(A\\oplus B)$."
            ),
        },
        {
            "fraction": 0.78,
            "topic_name": "Sequential Circuits, Flip-Flops & Counters",
            "category": "comparison",
            "title": "Flip-Flop Characteristic Equations & Counters",
            "highlight_formula": "JK: $Q^+ = JQ' + K'Q$ | D: $Q^+ = D$ | T: $Q^+ = T \\oplus Q$ | Mod-$N$ FFs $= \\lceil \\log_2 N \\rceil$",
            "content": (
                "• **Race-Around Condition** in JK FF ($J=K=1$, level-triggered) -> Fixed by **Master-Slave** or **Edge-Triggering**.\n"
                "• **Ripple Counter** max clock freq: $f_{max} \\le \\frac{1}{n \\cdot t_{pd}}$ (synchronous: $\\frac{1}{t_{pd}}$).\n"
                "• **Ring Counter** ($n$ FFs): Mod-$n$; **Johnson Counter** ($n$ FFs): Mod-$2n$."
            ),
        },
    ],

    "COA": [
        {
            "fraction": 0.04,
            "topic_name": "Instruction Formats & Addressing Modes",
            "category": "trick",
            "title": "Expanding Opcode & Addressing Modes",
            "highlight_formula": "PC-Relative: $\\text{EA} = \\text{PC}_{next} + \\text{Offset}$ (for position-independent code!)",
            "content": (
                "• **Immediate**: Constant in instruction (0 memory refs).\n"
                "• **Indirect / Register Indirect**: Pointer dereference (`*p`).\n"
                "• **Auto-Increment / Indexed**: Array traversal & loops.\n"
                "• **Expanding Opcode Trick**: Total combinations $= 2^{k}$, subtract used codes $\\times 2^{r}$ for next format."
            ),
        },
        {
            "fraction": 0.22,
            "topic_name": "Control Unit & Performance",
            "category": "formula",
            "title": "CPU Time, CPI & Amdahl's Law",
            "highlight_formula": "$\\text{CPU Time} = \\frac{\\text{IC} \\times \\text{CPI}}{f_{clk}}$ | $\\text{Speedup} = \\frac{1}{(1-f) + f/S}$",
            "content": (
                "• **Hardwired Control**: Fast, inflexible (RISC). **Microprogrammed**: Slower, flexible (CISC).\n"
                "• **Horizontal** microinstruction: 1 bit/signal (wide, fast, parallel). **Vertical**: Encoded fields (narrow, uses decoders)."
            ),
        },
        {
            "fraction": 0.44,
            "topic_name": "Cache Mapping & Memory Hierarchy",
            "category": "formula",
            "title": "Cache Tag / Set / Offset Bit Split (100% Tested!)",
            "highlight_formula": "$\\text{PA bits} = \\text{Tag} + \\text{Set/Index} + \\text{Block Offset}$ | $\\text{Sets} = \\frac{\\text{CacheSize}}{\\text{BlockSize} \\times k}$",
            "content": (
                "• **Direct Mapped** ($k=1$): Tag $= \\text{PA} - \\log_2(\\text{CacheSize})$.\n"
                "• **Fully Associative** (1 set): Index bits $= 0$! Tag $= \\text{PA} - \\text{BlockOffset}$.\n"
                "• **Write-Through** updates cache + main memory; **Write-Back** sets **Dirty bit** (needs $+1$ tag bit/line).\n"
                "• **EMAT**: $T_{hit} + (1-h) \\cdot T_{miss}$ (simultaneous) or $h T_c + (1-h)(T_c + T_m)$ (hierarchical)."
            ),
        },
        {
            "fraction": 0.68,
            "topic_name": "Instruction Pipelining & Hazards",
            "category": "formula",
            "title": "Pipeline Speedup, Clock & Stalls",
            "highlight_formula": "$T_{clk} = \\max(T_{stage}) + T_{latch}$ | $k$-stage Speedup $= \\frac{n \\cdot k}{k + n - 1} \\to k$ (ideal)",
            "content": (
                "• **CPI with stalls**: $\\text{CPI} = 1 + \\text{Avg Stall Cycles per Instruction}$.\n"
                "• **Data Hazards**: RAW (true dep — cannot rename away!), WAR & WAW (false deps — fixed by **Register Renaming**).\n"
                "• **Operand Forwarding** eliminates RAW stalls except **Load-Use** hazard (still 1 stall!).\n"
                "• **Control Hazard**: Branch penalty $= (\\text{Branch Stage} - 1)$ cycles."
            ),
        },
        {
            "fraction": 0.86,
            "topic_name": "I/O, Interrupts & DMA",
            "category": "remember",
            "title": "DMA Modes & Interrupt Cycle",
            "highlight_formula": "Cycle Stealing: CPU & DMA interleave bus | Burst Mode: DMA locks bus for entire block",
            "content": (
                "• **Interrupt**: CPU finishes **current instruction** before servicing IRQ (DMA pauses after **current bus cycle**!).\n"
                "• **Vectored Interrupt**: Device supplies ISR address directly (no polling)."
            ),
        },
    ],

    "TOC": [
        {
            "fraction": 0.04,
            "topic_name": "DFA, NFA & Regular Expressions",
            "category": "trick",
            "title": "DFA State Count & Equivalence Rules",
            "highlight_formula": "Every NFA ($n$ states) $\\equiv$ DFA ($\le 2^n$ states) | Minimal DFA is UNIQUE!",
            "content": (
                "• **Divisibility by $k$** in binary: Need **$k$ states** (remainders $0 \\dots k-1$).\n"
                "• **Substring of length $k$**: Usually $k+1$ states; **$k$-th symbol from end** = $2^k$ states in DFA ($k+1$ in NFA!).\n"
                "• **Myhill-Nerode**: Min DFA states = Number of equivalence classes of $R_L$."
            ),
        },
        {
            "fraction": 0.22,
            "topic_name": "Regular & Context-Free Languages",
            "category": "comparison",
            "title": "Chomsky Hierarchy & Closure Properties Table",
            "highlight_formula": "REG $\\subset$ DCFL $\\subset$ CFL $\\subset$ CSL $\\subset$ REC $\\subset$ RE",
            "content": (
                "• **REG**: Closed under ALL (Union, Concat, Kleene, **Complement, Intersection, Difference, Reversal**).\n"
                "• **DCFL**: Closed under **Complement**, NOT under Union or Intersection!\n"
                "• **CFL**: Closed under Union, Concat, Kleene, Reversal; **NOT closed** under **Intersection & Complement**!\n"
                "• **CFL $\\cap$ REG = ALWAYS CFL** (Super useful trick for proving non-CFLs!)."
            ),
        },
        {
            "fraction": 0.42,
            "topic_name": "CFG, CNF & Pushdown Automata",
            "category": "formula",
            "title": "CNF Derivation Length & PDA Power",
            "highlight_formula": "CNF string of length $n \\ge 1$ takes EXACTLY $2n - 1$ steps!",
            "content": (
                "• **DPDA** (Deterministic PDA) $\\subsetneq$ **NPDA** (unlike DFA = NFA!).\n"
                "• **Classic Non-REG but DCFL**: $\\{a^n b^n\\}$, palindromes with center marker $wcw^R$.\n"
                "• **CFL but NOT DCFL**: Even palindromes $ww^R$ (requires non-determinism).\n"
                "• **NOT CFL**: $\\{a^n b^n c^n\\}$, $\\{ww\\}$."
            ),
        },
        {
            "fraction": 0.64,
            "topic_name": "Turing Machines, REC & RE Languages",
            "category": "remember",
            "title": "Recursive (Decidable) vs Recursively Enumerable",
            "highlight_formula": "$L$ is Recursive $\\iff$ BOTH $L$ and $\\overline{L}$ are Recursively Enumerable!",
            "content": (
                "• **Countable vs Uncountable**: Set of all TMs/programs is **Countable**; set of all languages $2^{\\Sigma^*}$ is **Uncountable**.\n"
                "• **REC** is closed under Complement; **RE** is **NOT** closed under Complement.\n"
                "• If $L$ is RE but not REC, then $\\overline{L}$ is **NOT even RE**!"
            ),
        },
        {
            "fraction": 0.82,
            "topic_name": "Decidability & Rice's Theorem",
            "category": "trap",
            "title": "Decidability & Rice's Theorem Instant Check",
            "highlight_formula": "Rice's Theorem: EVERY non-trivial semantic property of $L(M)$ for TMs is UNDECIDABLE!",
            "content": (
                "• **REG**: Emptiness, Finiteness, Equivalence, Membership -> **ALL Decidable**!\n"
                "• **CFL**: Emptiness, Finiteness, Membership ($O(n^3)$ CYK) -> **Decidable**; **Equivalence, Ambiguity, Regularity, $L=\\Sigma^*$ -> UNDECIDABLE**!\n"
                "• **TM**: Halting ($HALT_{TM}$), $A_{TM}$, $E_{TM}$ are **Undecidable** ($A_{TM}, HALT_{TM}$ are RE; $\\overline{A_{TM}}, E_{TM}$ are NOT RE)."
            ),
        },
    ],

    "ALGO": [
        {
            "fraction": 0.04,
            "topic_name": "Asymptotic Notation & Recurrences",
            "category": "trick",
            "title": "Master Theorem 10-Second Rule",
            "highlight_formula": "$T(n) = aT(n/b) + \\Theta(n^d \\log^k n)$: Compare $n^{\\log_b a}$ vs $f(n)$",
            "content": (
                "• Case 1 ($f(n) = O(n^{\\log_b a - \\epsilon})$): $T(n) = \\Theta(n^{\\log_b a})$.\n"
                "• Case 2 ($f(n) = \\Theta(n^{\\log_b a} \\log^k n), k \\ge 0$): $T(n) = \\Theta(n^{\\log_b a} \\log^{k+1} n)$.\n"
                "• Case 3 ($f(n) = \\Omega(n^{\\log_b a + \\epsilon})$ + regularity): $T(n) = \\Theta(f(n))$.\n"
                "• **Hierarchy**: $1 < \\log \\log n < \\log n < n^{0.5} < n < n\\log n < n^2 < 2^n < n! < n^n$."
            ),
        },
        {
            "fraction": 0.22,
            "topic_name": "Sorting & Searching",
            "category": "comparison",
            "title": "Sorting Algorithms Time, Space & Stability",
            "highlight_formula": "Comparison Sort Lower Bound: $\\Omega(n \\log n)$ | Counting/Radix: $O(n+k)$",
            "content": (
                "• **Merge Sort**: Always $\\Theta(n \\log n)$, **Stable**, $O(n)$ space.\n"
                "• **Quick Sort**: Avg $O(n \\log n)$, Worst **$O(n^2)$** (already sorted!), **Unstable**, $O(\\log n)$ stack.\n"
                "• **Heap Sort**: Always $O(n \\log n)$, **Unstable**, $O(1)$ space.\n"
                "• **Insertion Sort**: Best $O(n)$ (nearly sorted!), **Stable**, $O(1)$ space."
            ),
        },
        {
            "fraction": 0.40,
            "topic_name": "Hashing",
            "category": "formula",
            "title": "Hashing Load Factor & Collision Formulas",
            "highlight_formula": "Load Factor $\\alpha = n/m$ | Expected Chain Lookup (unsucc): $O(1+\\alpha)$",
            "content": (
                "• **Linear Probing**: Suffers **Primary Clustering**; **Quadratic**: Secondary clustering.\n"
                "• **Double Hashing**: Best open addressing (free of primary & secondary clustering).\n"
                "• **Birthday Paradox**: 50% collision at $\\approx \\sqrt{m}$ keys."
            ),
        },
        {
            "fraction": 0.56,
            "topic_name": "Greedy & Dynamic Programming",
            "category": "trap",
            "title": "Greedy vs DP Classic Problems",
            "highlight_formula": "Fractional Knapsack = Greedy $O(n\\log n)$ | 0/1 Knapsack = DP $O(nW)$ (Pseudo-Poly!)",
            "content": (
                "• **Greedy Works**: Huffman Coding $O(n\\log n)$, Activity Selection, Fractional Knapsack, Prim's, Kruskal's, Dijkstra (non-negative weights!).\n"
                "• **DP Required**: Matrix Chain Mult $O(n^3)$, LCS $O(mn)$, 0/1 Knapsack, Bellman-Ford, Floyd-Warshall, Optimal BST."
            ),
        },
        {
            "fraction": 0.76,
            "topic_name": "Graph Algorithms (BFS, DFS, MST, Shortest Paths)",
            "category": "formula",
            "title": "Graph Algorithms Complexity & Properties",
            "highlight_formula": "Dijkstra: $O((V+E)\\log V)$ | Bellman-Ford: $O(VE)$ | Floyd-Warshall: $O(V^3)$",
            "content": (
                "• **DFS Edges** in undirected graph: ONLY **Tree** and **Back** edges (NO forward/cross edges!).\n"
                "• **Cycle in Directed Graph**: $\\iff$ Back edge in DFS; **DAG Topological Sort**: $O(V+E)$.\n"
                "• **Unique MST**: Guaranteed if all edge weights are **distinct** (Cycle/Cut Property).\n"
                "• **Dijkstra Trap**: Fails with **negative edges**; Bellman-Ford detects negative cycles."
            ),
        },
        {
            "fraction": 0.90,
            "topic_name": "P, NP & NP-Completeness",
            "category": "remember",
            "title": "NP-Complete Problems & Reductions",
            "highlight_formula": "To prove $X$ is NP-Hard: Reduce KNOWN NPC $Y \\le_p X$ (from known to new!)",
            "content": (
                "• **Famous NPC**: SAT, 3-SAT, Clique, Vertex Cover, Independent Set, Hamiltonian Cycle, TSP (decision), Subset Sum, Graph 3-Coloring.\n"
                "• **In P**: 2-SAT, 2-Coloring, Shortest Path, Eulerian Circuit, MST."
            ),
        },
    ],

    "CD": [
        {
            "fraction": 0.05,
            "topic_name": "Compiler Phases & Lexical Analysis",
            "category": "remember",
            "title": "6 Phases of Compiler & Tokenization",
            "highlight_formula": "Lex -> Syntax -> Semantic -> IR Gen -> Code Opt -> Target Code Gen",
            "content": (
                "• **Front-End** (Machine-independent): Lex, Syntax, Semantic, IR.\n"
                "• **Back-End** (Machine-dependent): Target Optimization, Code Gen.\n"
                "• **Lexical Analyzer** uses **DFA/Regular Expressions** (Longest Match / Maximal Munch rule)."
            ),
        },
        {
            "fraction": 0.25,
            "topic_name": "Top-Down Parsing & LL(1)",
            "category": "formula",
            "title": "FIRST, FOLLOW & LL(1) Conditions",
            "highlight_formula": "Power: $\\text{LL}(1) \\subset \\text{LR}(0) \\subset \\text{SLR}(1) \\subset \\text{LALR}(1) \\subset \\text{LR}(1)$",
            "content": (
                "• **Left-recursive** OR **non-left-factored** OR **ambiguous** grammar is **NEVER LL(1)**!\n"
                "• **LL(1) Rule** for $A \\to \\alpha | \\beta$: $\\text{FIRST}(\\alpha) \\cap \\text{FIRST}(\\beta) = \\emptyset$; if $\\alpha \\Rightarrow^* \\epsilon$, $\\text{FIRST}(\\beta) \\cap \\text{FOLLOW}(A) = \\emptyset$."
            ),
        },
        {
            "fraction": 0.50,
            "topic_name": "Bottom-Up Parsing (LR, SLR, LALR, CLR)",
            "category": "trap",
            "title": "Shift-Reduce / Reduce-Reduce Conflicts",
            "highlight_formula": "LALR(1) merges CLR(1) states with same LR(0) core -> Can add R-R, NEVER S-R!",
            "content": (
                "• **Operator Precedence Parser** is the ONLY parser that can handle some **ambiguous** grammars.\n"
                "• **CLR(1)** has the most states; **SLR(1) & LR(0)** have the fewest (same # of states as LALR(1)!).\n"
                "• Ambiguous grammar is **NEVER LR(k)** for any $k$."
            ),
        },
        {
            "fraction": 0.72,
            "topic_name": "SDT, S-Attributed & L-Attributed",
            "category": "comparison",
            "title": "Synthesized vs Inherited Attributes",
            "highlight_formula": "S-Attributed $\\subset$ L-Attributed | S-Attr -> Bottom-up (LR) | L-Attr -> Top-down (LL)",
            "content": (
                "• **S-Attributed**: ONLY **synthesized** attributes (computed from children).\n"
                "• **L-Attributed**: Synthesized + **restricted inherited** (only from parent or **left** siblings)."
            ),
        },
        {
            "fraction": 0.88,
            "topic_name": "IR, SSA & Data-Flow Optimization",
            "category": "remember",
            "title": "Three-Address Code, DAG & Liveness",
            "highlight_formula": "Live Variable Analysis = Backward Data-Flow | Reaching Definitions = Forward",
            "content": (
                "• **SSA Form**: Every variable assigned **exactly once** (uses $\\phi$-functions at join nodes).\n"
                "• **Basic Block**: Single entry, single exit (leaders = 1st stmt, jump targets, stmts right after jumps).\n"
                "• **DAG** inside a basic block automatically detects **Common Subexpressions** and dead code."
            ),
        },
    ],

    "GA": [
        {
            "fraction": 0.05,
            "topic_name": "Quantitative & Number Shortcuts",
            "category": "trick",
            "title": "Percentages, Ratios & Last Digit Cyclicity",
            "highlight_formula": "Successive % change $a, b$: $a + b + \\frac{ab}{100}$ | Avg Speed (equal dist) = $\\frac{2xy}{x+y}$",
            "content": (
                "• **Unit Digit Cyclicity**: Max cycle length is **4** (compute $power \\bmod 4$, if 0 use 4!).\n"
                "• **Work & Time**: Combined time $= \\frac{AB}{A+B}$."
            ),
        },
        {
            "fraction": 0.50,
            "topic_name": "Clocks, Calendars & Geometry",
            "category": "formula",
            "title": "Clock Angle & Mensuration Formulas",
            "highlight_formula": "Clock Angle $\\theta = |30H - 5.5M|$ | Hands coincide 11 times in 12 hrs",
            "content": (
                "• **Opposite ($180^\\circ$)**: 11 times/12h; **Right angle ($90^\\circ$)**: 22 times/12h.\n"
                "• **Logarithm**: $\\log_b(a) = \\frac{\\ln a}{\\ln b}$; $\\log(xy) = \\log x + \\log y$."
            ),
        },
    ],
}


def resolve_kb_key(subject_code: str, title: str) -> str:
    """Map a VideoLecture (subject_code + title) to the best matching KB pack."""
    code = (subject_code or "").upper()
    t = (title or "").lower()

    if code == "EM":
        if "linear" in t:
            return "EM_LINEAR_ALGEBRA"
        if "calculus" in t:
            return "EM_CALCULUS"
        if "probab" in t or "stat" in t:
            return "EM_PROBABILITY"
        return "EM_DISCRETE"
    if code == "PDS":
        if "programming in c" in t or t.strip() == "c":
            return "PDS_C"
        return "PDS"
    if code in GATE_NOTES_KB:
        return code
    return "GA"
