import java.math.BigInteger;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

public final class CashLadderTest {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        LocalDate asOf = LocalDate.parse("2026-12-10");
        var opening = Map.of("USD", BigInteger.valueOf(10000), "EUR", BigInteger.valueOf(50000),
                             "JPY", BigInteger.ZERO, "KWD", BigInteger.ZERO);
        var result = CashLadder.build(asOf, opening, List.of(
            CashLadder.parse("S,2026-12-09,USD,SETTLED,8000"),
            CashLadder.parse("O,2026-12-09,USD,CONFIRMED,-9999"),
            CashLadder.parse("A,2026-12-10,USD,CONFIRMED,-16000"),
            CashLadder.parse("A,2026-12-10,USD,CONFIRMED,-16000"),
            CashLadder.parse("F,2026-12-10,USD,FORECAST,20000"),
            CashLadder.parse("B,2026-12-11,USD,CONFIRMED,6000"),
            CashLadder.parse("C,2026-12-12,EUR,CONFIRMED,-50000"),
            CashLadder.parse("C,2026-12-12,EUR,CONFIRMED,-90000"),
            CashLadder.parse("J,2026-12-10,JPY,CONFIRMED,165"),
            CashLadder.parse("K,2026-12-10,KWD,CONFIRMED,725"),
            CashLadder.parse("X,2026-12-10,GBP,CONFIRMED,5000")
        ));
        var usd = result.days().stream().filter(day -> day.currency().equals("USD")).toList();
        check(usd.size() == 2 && usd.get(0).date().equals(asOf) && usd.get(1).date().equals(asOf.plusDays(1)), "value dates");
        check(usd.get(0).confirmed().equals(BigInteger.valueOf(-6000)), "same-day settlement and historical exclusions");
        check(usd.get(0).projected().equals(BigInteger.valueOf(14000)), "forecast carried separately");
        check(usd.get(0).gap().equals(BigInteger.valueOf(6000)), "forecast cannot cover confirmed gap");
        check(usd.get(1).gap().signum() == 0 && usd.get(1).confirmed().signum() == 0, "exact zero clears gap");
        check(usd.get(1).projected().equals(BigInteger.valueOf(20000)), "forecast persists in projected balance");
        var eur = result.days().stream().filter(day -> day.currency().equals("EUR")).toList();
        check(eur.size() == 1 && eur.get(0).confirmed().equals(opening.get("EUR")), "quarantine both conflicting flows");
        check(result.diagnostics().size() == 5, "all exclusions recorded");
        check(CashLadder.display("JPY", BigInteger.valueOf(165)).equals("165"), "zero-decimal currency");
        check(CashLadder.display("KWD", BigInteger.valueOf(725)).equals("0.725"), "three-decimal currency");
        check(CashLadder.display("USD", BigInteger.valueOf(-6000)).equals("-60.00"), "signed two-decimal currency");
        check(result.days().stream().noneMatch(day -> day.currency().equals("GBP")), "missing opening rejected");
        System.out.println("Cash ladder: 12 checks passed.");
    }
}
