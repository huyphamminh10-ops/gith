# role_distributor.py
# Bộ phân chia role thông minh cho Anomalies game
# Tỉ lệ mục tiêu: 60% Survivors | 30% Anomalies | 10% Unknown
# Đảm bảo cân bằng, không trùng unique role, không thiếu vai trò cốt lõi

import random
import math


# ══════════════════════════════════════════════════════════════════
# BẢNG META ROLE — Định nghĩa trọng số và ràng buộc từng role
# ══════════════════════════════════════════════════════════════════

# weight: xác suất chọn (cao hơn = dễ xuất hiện hơn)
# min_players: số người chơi tối thiểu để role này xuất hiện
# max_count: số lượng tối đa trong 1 trận (None = dùng class attribute)
# core: luôn có mặt nếu đủ slot (ưu tiên tuyệt đối)
# requires: role khác phải có trước (tên role)

SURVIVORS_META = {
    "Civilian":         {"weight": 10, "min_players": 5,  "max_count": 12, "core": True},
    "Investigator":     {"weight": 6,  "min_players": 8,  "max_count": 2,  "core": False},
    "Jailor":           {"weight": 5,  "min_players": 10, "max_count": 1,  "core": False},
    "Mayor":            {"weight": 4,  "min_players": 10, "max_count": 1,  "core": False},
    "Mayor's Aide":     {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False,
                         "requires": "Mayor"},
    "Medium":           {"weight": 4,  "min_players": 8,  "max_count": 1,  "core": False},
    "Psychic":          {"weight": 4,  "min_players": 8,  "max_count": 1,  "core": False},
    "Retributionist":   {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "Sheriff":          {"weight": 5,  "min_players": 8,  "max_count": 1,  "core": False},
    "Spy":              {"weight": 4,  "min_players": 10, "max_count": 1,  "core": False},
    "The Architect":    {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "The Archivist":    {"weight": 3,  "min_players": 10, "max_count": 1,  "core": False},
    "The Avenger":      {"weight": 2,  "min_players": 15, "max_count": 1,  "core": False},
    "The Overseer":     {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "The Sleeper":      {"weight": 2,  "min_players": 10, "max_count": 1,  "core": False},
    "Trapper":          {"weight": 4,  "min_players": 8,  "max_count": 1,  "core": False},
    "Vigilante":        {"weight": 4,  "min_players": 8,  "max_count": 2,  "core": False},
}

ANOMALIES_META = {
    "Anomaly":              {"weight": 10, "min_players": 5,  "max_count": 7,  "core": True},
    "Overlord":             {"weight": 5,  "min_players": 10, "max_count": 1,  "core": False},
    "Janitor":              {"weight": 4,  "min_players": 10, "max_count": 1,  "core": False},
    "The Glitch-Stalker":   {"weight": 4,  "min_players": 8,  "max_count": 1,  "core": False},
    "The Harbinger":        {"weight": 3,  "min_players": 15, "max_count": 1,  "core": False},
    "The Puppeteer":        {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "The Dark-Architect":   {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "The Bio-Mimic":        {"weight": 3,  "min_players": 10, "max_count": 1,  "core": False},
    "The Neuro-Parasite":   {"weight": 3,  "min_players": 12, "max_count": 1,  "core": False},
    "The Glitch-Worm":      {"weight": 3,  "min_players": 10, "max_count": 1,  "core": False},
    # Các role dưới đây chưa fully integrated với GameEngine → weight thấp
    "The Executioner-Anomaly": {"weight": 2, "min_players": 15, "max_count": 1, "core": False},
    "The False-Signal":     {"weight": 2,  "min_players": 15, "max_count": 1,  "core": False},
    "The Paper-Shredder":   {"weight": 2,  "min_players": 15, "max_count": 1,  "core": False},
    "The Static-Emitter":   {"weight": 1,  "min_players": 20, "max_count": 1,  "core": False},
    "The Whisper-Thief":    {"weight": 1,  "min_players": 20, "max_count": 1,  "core": False},
}

UNKNOWN_META = {
    "Serial Killer":      {"weight": 6,  "min_players": 8,  "max_count": 1,  "core": True},
    "The Corrupted AI":   {"weight": 4,  "min_players": 15, "max_count": 1,  "core": False},
    "The Doomsday Clock": {"weight": 3,  "min_players": 15, "max_count": 1,  "core": False},
    "The Dreamweaver":    {"weight": 3,  "min_players": 15, "max_count": 1,  "core": False},
    "The Ghost Ship":     {"weight": 2,  "min_players": 20, "max_count": 1,  "core": False},
    "The Glitch-Worm":    {"weight": 2,  "min_players": 18, "max_count": 1,  "core": False},
    "The Time-Weaver":    {"weight": 3,  "min_players": 15, "max_count": 1,  "core": False},
    "The Psychopath":     {"weight": 2,  "min_players": 20, "max_count": 1,  "core": False},
}


# ══════════════════════════════════════════════════════════════════
# BALANCE TABLE — Số lượng role đặc biệt tối đa theo quy mô lobby
# Ngăn 1 phe có quá nhiều power role làm mất cân bằng
# ══════════════════════════════════════════════════════════════════

def get_max_power_roles(total: int, team: str) -> int:
    """Số lượng power role (non-core) tối đa cho mỗi phe theo quy mô."""
    if team == "Survivors":
        if total < 10:  return 1
        if total < 15:  return 2
        if total < 20:  return 3
        if total < 30:  return 5
        return 7
    elif team == "Anomalies":
        if total < 10:  return 1
        if total < 15:  return 2
        if total < 20:  return 3
        if total < 30:  return 4
        return 6
    else:  # Unknown
        if total < 10:  return 1
        if total < 15:  return 1
        if total < 20:  return 2
        return 3


# ══════════════════════════════════════════════════════════════════
# CORE ENGINE
# ══════════════════════════════════════════════════════════════════

class RoleDistributor:
    """
    Phân chia role thông minh theo tỉ lệ 60/30/10.
    Đảm bảo:
      - Không vượt max_count của từng role
      - Không xuất hiện role khi chưa đủ min_players
      - Luôn có đủ role cốt lõi (core=True)
      - Không mất cân bằng power role
      - Mayor's Aide chỉ xuất hiện khi có Mayor
    """

    def __init__(self, role_classes: list):
        """
        role_classes: danh sách class từ load_role_classes()
                      gồm cả survivors + anomalies + unknown gộp lại
        """
        # Tạo map name → class
        self._class_map: dict[str, type] = {
            cls.name: cls for cls in role_classes
        }

    def distribute(self, members: list) -> dict:
        """
        Phân chia role cho danh sách members.

        Trả về: {member.id: RoleInstance}
        """
        total = len(members)
        if total < 5:
            raise ValueError(f"Cần ít nhất 5 người chơi, hiện có {total}.")

        # ── Tính số slot mỗi phe ──────────────────────────────────
        n_survivors = math.ceil(total * 0.60)
        n_unknowns  = max(1, round(total * 0.10))
        n_anomalies = total - n_survivors - n_unknowns

        # Đảm bảo Anomalies ≥ 1
        if n_anomalies < 1:
            n_anomalies  = 1
            n_survivors -= 1

        print(
            f"[Distributor] {total} người chơi → "
            f"Survivors={n_survivors} | Anomalies={n_anomalies} | Unknown={n_unknowns}"
        )

        # ── Build pool từng phe ───────────────────────────────────
        s_pool = self._build_pool("Survivors", SURVIVORS_META, n_survivors, total)
        a_pool = self._build_pool("Anomalies", ANOMALIES_META, n_anomalies, total)
        u_pool = self._build_pool("Unknown",   UNKNOWN_META,   n_unknowns,  total)

        # ── Kiểm tra requires (Mayor's Aide cần Mayor) ───────────
        s_pool = self._apply_requires(s_pool)

        full_pool = s_pool + a_pool + u_pool

        # Phòng trường hợp lệch số lượng do rounding
        full_pool = self._fix_size(full_pool, total, n_survivors, n_anomalies, n_unknowns)

        random.shuffle(full_pool)

        # ── Gán role cho member ───────────────────────────────────
        result = {}
        for member, role_name in zip(members, full_pool):
            cls = self._class_map.get(role_name)
            if cls is None:
                # Fallback: Civilian nếu không tìm thấy class
                cls = self._class_map.get("Civilian") or self._class_map.get("Anomaly")
            if cls:
                result[member.id] = cls(member)
            else:
                print(f"[Distributor] ⚠ Không tìm thấy class cho role '{role_name}'!")

        self._log_summary(result)
        return result

    # ── BUILD POOL ────────────────────────────────────────────────

    def _build_pool(self, team: str, meta: dict, count: int, total_players: int) -> list[str]:
        """Xây dựng danh sách role names cho 1 phe, đủ `count` slot."""

        # Lọc role phù hợp với quy mô lobby
        eligible = {
            name: m for name, m in meta.items()
            if total_players >= m["min_players"]
            and name in self._class_map  # Class phải được load
        }

        if not eligible:
            # Fallback cứng
            fallback = "Civilian" if team == "Survivors" else ("Anomaly" if team == "Anomalies" else "Serial Killer")
            return [fallback] * count

        max_power = get_max_power_roles(total_players, team)
        pool      = []
        used      = {}   # {name: số lần đã dùng}
        power_used = 0   # Số power role (non-core) đã thêm

        # ── Pass 1: Core roles trước ──────────────────────────────
        core_roles = [n for n, m in eligible.items() if m.get("core")]
        for name in core_roles:
            max_c = eligible[name]["max_count"]
            # Core role: thêm ít nhất 1, nhưng không vượt max_count
            if len(pool) < count:
                pool.append(name)
                used[name] = used.get(name, 0) + 1

        # ── Pass 2: Power roles theo weight ───────────────────────
        power_roles = {
            n: m for n, m in eligible.items()
            if not m.get("core") and m["max_count"] == 1
        }

        while len(pool) < count and power_used < max_power and power_roles:
            names   = list(power_roles.keys())
            weights = [power_roles[n]["weight"] for n in names]
            chosen  = random.choices(names, weights=weights, k=1)[0]

            cur_count = used.get(chosen, 0)
            max_c     = power_roles[chosen]["max_count"]

            if cur_count < max_c:
                pool.append(chosen)
                used[chosen] = cur_count + 1
                power_used  += 1
                # Unique role → xóa khỏi pool
                if max_c == 1:
                    del power_roles[chosen]

        # ── Pass 3: Lấp đầy bằng core (repeatable) ───────────────
        repeatable_cores = [n for n in core_roles if eligible[n]["max_count"] > 1]
        if not repeatable_cores:
            # Dùng cái có max_count cao nhất
            repeatable_cores = sorted(
                core_roles,
                key=lambda n: eligible[n]["max_count"],
                reverse=True
            )[:1]

        while len(pool) < count:
            if not repeatable_cores:
                break
            name  = random.choice(repeatable_cores)
            max_c = eligible[name]["max_count"]
            if used.get(name, 0) < max_c:
                pool.append(name)
                used[name] = used.get(name, 0) + 1
            else:
                # Hết slot của core này → xóa
                repeatable_cores.remove(name)

        return pool[:count]

    # ── REQUIRES CHECK ────────────────────────────────────────────

    def _apply_requires(self, pool: list[str]) -> list[str]:
        """Loại bỏ role có requires nếu required role không có trong pool."""
        for name, meta in SURVIVORS_META.items():
            req = meta.get("requires")
            if req and name in pool and req not in pool:
                pool.remove(name)
                # Thay bằng Civilian
                pool.append("Civilian")
                print(f"[Distributor] '{name}' bị loại vì thiếu '{req}', thay bằng Civilian.")
        return pool

    # ── FIX SIZE ──────────────────────────────────────────────────

    def _fix_size(
        self, pool: list[str], total: int,
        n_s: int, n_a: int, n_u: int
    ) -> list[str]:
        """Đảm bảo pool có đúng `total` phần tử."""
        diff = total - len(pool)
        if diff > 0:
            # Thiếu → thêm Civilian
            pool += ["Civilian"] * diff
            print(f"[Distributor] Thiếu {diff} slot, thêm Civilian.")
        elif diff < 0:
            pool = pool[:total]
            print(f"[Distributor] Thừa {-diff} slot, cắt bớt.")
        return pool

    # ── LOG ───────────────────────────────────────────────────────

    def _log_summary(self, result: dict):
        from collections import Counter
        counts   = Counter(type(r).__name__ for r in result.values())
        by_team  = {}
        for role in result.values():
            t = getattr(role, "team", "?")
            by_team.setdefault(t, []).append(role.name)

        print("[Distributor] ══ Kết quả phân chia ══")
        for team, roles in by_team.items():
            summary = ", ".join(sorted(set(roles)))
            print(f"  {team}: {len(roles)} người → {summary}")


# ══════════════════════════════════════════════════════════════════
# COMPATIBILITY WRAPPER — cho game.py và bot.py dùng
# ══════════════════════════════════════════════════════════════════

def distribute_roles(members: list, role_classes: list) -> dict:
    """
    Hàm tiện ích gọi nhanh.

    Args:
        members:      list[discord.Member] — danh sách người chơi đã random shuffle
        role_classes: list[type]           — từ load_role_classes() trong bot.py

    Returns:
        {member.id: RoleInstance}
    """
    distributor = RoleDistributor(role_classes)
    return distributor.distribute(members)


# ══════════════════════════════════════════════════════════════════
# BALANCE VALIDATOR — Kiểm tra cân bằng trước khi game bắt đầu
# ══════════════════════════════════════════════════════════════════

def validate_balance(roles: dict) -> tuple[bool, str]:
    """
    Kiểm tra xem phân chia có cân bằng không.

    Returns:
        (ok: bool, message: str)
    """
    from collections import Counter

    team_count: Counter = Counter()
    for role in roles.values():
        team_count[getattr(role, "team", "Unknown")] += 1

    total     = len(roles)
    survivors = team_count.get("Survivors", 0)
    anomalies = team_count.get("Anomalies", 0)
    unknowns  = sum(
        v for k, v in team_count.items()
        if k not in ("Survivors", "Anomalies")
    )

    issues = []

    # Survivors phải nhiều hơn Anomalies ít nhất 1 người
    if survivors <= anomalies:
        issues.append(f"Survivors ({survivors}) ≤ Anomalies ({anomalies})")

    # Anomalies không được quá 40% tổng (tránh áp đảo)
    if total > 0 and anomalies / total > 0.40:
        issues.append(f"Anomalies chiếm {anomalies/total:.0%} > 40%")

    # Phải có ít nhất 1 Unknown
    if unknowns == 0:
        issues.append("Không có Unknown Entity nào")

    if issues:
        return False, " | ".join(issues)
    return True, "✅ Cân bằng ổn định"

