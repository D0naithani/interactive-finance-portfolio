import java.io.IOException;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Currency;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class CashLadder {
    private static final BigInteger ZERO = BigInteger.ZERO;
    enum Status { SETTLED, CONFIRMED, FORECAST }
    record Flow(String id, LocalDate date, String currency, Status status, BigInteger minorUnits) {}
    record Day(LocalDate date, String currency, BigInteger confirmed, BigInteger projected) {
        BigInteger gap() {
            return confirmed.min(ZERO).negate();
        }
    }
    record Result(List<Day> days, List<String> diagnostics) {}
    record Delta(BigInteger confirmed, BigInteger forecast) {
        Delta add(Flow flow) {
            return flow.status() == Status.CONFIRMED ? new Delta(confirmed.add(flow.minorUnits()), forecast)
                : new Delta(confirmed, forecast.add(flow.minorUnits()));
        }
    }

    static Result build(LocalDate asOf, Map<String, BigInteger> opening, List<Flow> flows) {
        var byId = new LinkedHashMap<String, Flow>();
        Set<String> conflicts = new LinkedHashSet<>();
        var diagnostics = new ArrayList<String>();
        for (Flow flow : flows) {
            Flow previous = byId.putIfAbsent(flow.id(), flow);
            if (previous != null) {
                if (previous.equals(flow)) diagnostics.add(flow.id() + ": exact duplicate ignored");
                else if (conflicts.add(flow.id())) diagnostics.add(flow.id() + ": conflicting ID quarantined");
            }
        }

        var schedule = new TreeMap<String, TreeMap<LocalDate, Delta>>();
        opening.keySet().forEach(currency -> {
            decimals(currency);
            var dates = new TreeMap<LocalDate, Delta>();
            dates.put(asOf, new Delta(ZERO, ZERO));
            schedule.put(currency, dates);
        });
        for (Flow flow : byId.values()) {
            if (conflicts.contains(flow.id())) continue;
            var dates = schedule.get(flow.currency());
            if (dates == null) {
                diagnostics.add(flow.id() + ": opening balance missing for " + flow.currency());
            } else if (flow.status() == Status.SETTLED) {
                String reason = flow.date().isBefore(asOf) ? "settled before opening, excluded"
                    : "settled row on or after opening, excluded for review";
                diagnostics.add(flow.id() + ": " + reason);
            } else if (flow.date().isBefore(asOf)) {
                diagnostics.add(flow.id() + ": overdue unsettled flow excluded for review");
            } else {
                var delta = dates.getOrDefault(flow.date(), new Delta(ZERO, ZERO));
                dates.put(flow.date(), delta.add(flow));
            }
        }

        var rows = new ArrayList<Day>();
        schedule.forEach((currency, dates) -> {
            BigInteger confirmed = opening.get(currency);
            BigInteger projected = confirmed;
            for (var entry : dates.entrySet()) {
                Delta delta = entry.getValue();
                confirmed = confirmed.add(delta.confirmed());
                projected = projected.add(delta.confirmed()).add(delta.forecast());
                rows.add(new Day(entry.getKey(), currency, confirmed, projected));
            }
        });
        return new Result(List.copyOf(rows), List.copyOf(diagnostics));
    }

    static Flow parse(String line) {
        String[] fields = line.split(",", -1);
        if (fields.length != 5 || !fields[0].matches("[A-Z0-9-]{1,30}")) {
            throw new IllegalArgumentException("Expected five fields and a valid flow ID");
        }
        decimals(fields[2]);
        return new Flow(fields[0], LocalDate.parse(fields[1]), fields[2], Status.valueOf(fields[3]),
                        new BigInteger(fields[4]));
    }

    private static int decimals(String code) {
        int scale = Currency.getInstance(code).getDefaultFractionDigits();
        if (scale < 0) throw new IllegalArgumentException("Currency lacks a minor-unit scale: " + code);
        return scale;
    }

    static String display(String currency, BigInteger amount) {
        return new BigDecimal(amount, decimals(currency)).toPlainString();
    }

    private static List<String> csv(String path, String header) throws IOException {
        List<String> lines = Files.readAllLines(Path.of(path));
        if (lines.isEmpty() || !lines.get(0).equals(header)) {
            throw new IllegalArgumentException("Unexpected header for " + path);
        }
        return lines;
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            System.err.println("Usage: java CashLadder <as-of-date> <opening.csv> <flows.csv>");
            System.exit(2);
        }
        LocalDate asOf = LocalDate.parse(args[0]);
        List<String> balances = csv(args[1], "currency,minor_units");
        var opening = new TreeMap<String, BigInteger>();
        for (int i = 1; i < balances.size(); i++) {
            if (balances.get(i).isBlank()) continue;
            String[] fields = balances.get(i).split(",", -1);
            if (fields.length != 2) throw new IllegalArgumentException("Invalid opening row " + (i + 1));
            decimals(fields[0]);
            if (opening.putIfAbsent(fields[0], new BigInteger(fields[1])) != null) {
                throw new IllegalArgumentException("Duplicate opening currency " + fields[0]);
            }
        }
        if (opening.isEmpty()) throw new IllegalArgumentException("Provide at least one opening balance");

        List<String> transactions = csv(args[2], "id,value_date,currency,status,minor_units");
        var flows = new ArrayList<Flow>();
        for (int i = 1; i < transactions.size(); i++) {
            if (transactions.get(i).isBlank()) continue;
            try {
                flows.add(parse(transactions.get(i)));
            } catch (IllegalArgumentException | DateTimeParseException invalid) {
                System.out.printf("Line %d: %s%n", i + 1, invalid.getMessage());
            }
        }
        Result result = build(asOf, opening, flows);
        result.diagnostics().forEach(System.out::println);
        var firstGap = new LinkedHashMap<String, Day>();
        System.out.println("\nValue date   CCY         Confirmed         Projected               Gap");
        for (Day day : result.days()) {
            String currency = day.currency();
            System.out.printf("%-12s %-5s %17s %17s %17s%n", day.date(), currency,
                display(currency, day.confirmed()), display(currency, day.projected()), display(currency, day.gap()));
            if (day.gap().signum() > 0) firstGap.putIfAbsent(currency, day);
        }
        firstGap.forEach((code, day) ->
            System.out.printf("First confirmed gap: %s %s on %s%n", code, display(code, day.gap()), day.date()));
    }
}
