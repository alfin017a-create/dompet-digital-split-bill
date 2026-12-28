# Kontribusi modul UAS (SOLID SRP — Laporan Pengeluaran Bulanan) oleh Alfin Max Leandro (251110249)
from utils.iterator import TransactionIterator

OUTFLOW_TYPES = {"WITHDRAW", "TRANSFER", "BILL", "SPLIT_BILL"}


class MonthlyReportService:
    """Menyusun rekapitulasi pengeluaran bulanan per kategori dari riwayat transaksi."""

    @staticmethod
    def generate_category_summary(transactions: list, month_filter: str | None = None) -> dict:
        iterator = TransactionIterator(transactions, category_filter=None, month_filter=month_filter)
        per_category: dict[str, dict] = {}
        total_outflow = 0.0
        total_count = 0

        for trx in iterator:
            details = trx.get_details()
            if details["type"] not in OUTFLOW_TYPES:
                continue
            cat = details["category"]
            amt = float(details["amount"])
            if cat not in per_category:
                per_category[cat] = {"count": 0, "total": 0.0}
            per_category[cat]["count"] += 1
            per_category[cat]["total"] = round(per_category[cat]["total"] + amt, 2)
            total_outflow = round(total_outflow + amt, 2)
            total_count += 1

        for cat, row in per_category.items():
            row["percentage"] = round((row["total"] / total_outflow) * 100, 1) if total_outflow > 0 else 0.0

        return {
            "month": month_filter or "SEMUA",
            "categories": per_category,
            "total_amount": total_outflow,
            "total_transactions": total_count,
        }

    @staticmethod
    def format_cli_report(summary: dict, username: str) -> list[str]:
        lines = [
            f"--- LAPORAN PENGELUARAN BULANAN ({username.upper()} | Periode: {summary['month']}) ---"
        ]
        cats = summary["categories"]
        if not cats:
            lines.append("(Belum ada transaksi pengeluaran pada periode ini)")
            return lines

        for cat, info in sorted(cats.items(), key=lambda kv: kv[1]["total"], reverse=True):
            lines.append(
                f"• {cat:<12}: Rp{info['total']:>12,.2f} "
                f"({info['count']} trx | {info['percentage']:.1f}%)"
            )
        lines.append(
            f"TOTAL PENGELUARAN: Rp{summary['total_amount']:,.2f} ({summary['total_transactions']} transaksi)"
        )
        return lines
