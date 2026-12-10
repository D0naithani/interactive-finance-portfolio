import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class OrderReplay {
    enum Type { SUBMIT, ACK, FILL, CANCEL, REJECT }
    enum State { SUBMITTED, OPEN, PARTIAL, FILLED, CANCELLED, REJECTED }
    enum Outcome { APPLIED, DUPLICATE, REJECTED }

    record Event(String id, String orderId, long sequence, Type type, long quantity) {
        Event {
            require(id.matches("[A-Z0-9-]{1,30}"), "Invalid event ID");
            require(orderId.matches("[A-Z0-9-]{1,30}"), "Invalid order ID");
            require(sequence > 0, "Sequence must be positive");
            require(quantity >= 0, "Quantity cannot be negative");
        }
    }

    record Order(State state, long requested, long filled, long sequence) {
        long openQuantity() {
            return switch (state) {
                case SUBMITTED, OPEN, PARTIAL -> requested - filled;
                case FILLED, CANCELLED, REJECTED -> 0;
            };
        }
    }

    record Decision(Outcome outcome, String reason) {}

    static final class Replay {
        private final Map<String, Event> eventIds = new LinkedHashMap<>();
        private final Map<String, Order> orders = new LinkedHashMap<>();

        Decision apply(Event event) {
            Event seen = eventIds.putIfAbsent(event.id(), event);
            if (seen != null) {
                return seen.equals(event)
                    ? new Decision(Outcome.DUPLICATE, "Identical event already reviewed")
                    : new Decision(Outcome.REJECTED, "Conflicting payload for event ID");
            }
            try {
                Order next = transition(orders.get(event.orderId()), event);
                orders.put(event.orderId(), next);
                return new Decision(Outcome.APPLIED, next.state().name());
            } catch (IllegalArgumentException invalid) {
                return new Decision(Outcome.REJECTED, invalid.getMessage());
            }
        }

        Order order(String id) {
            return orders.get(id);
        }
    }

    private static Order transition(Order order, Event event) {
        if (event.type() == Type.SUBMIT) {
            require(order == null, "Order already exists");
            require(event.quantity() > 0, "Submit requires positive quantity");
            return new Order(State.SUBMITTED, event.quantity(), 0, event.sequence());
        }
        require(order != null, "Order has not been submitted");
        require(event.sequence() > order.sequence(), "Sequence is stale");
        if (event.type() != Type.FILL) {
            require(event.quantity() == 0, "Only submit and fill carry quantity");
        }
        return switch (event.type()) {
            case ACK -> {
                require(order.state() == State.SUBMITTED, "Acknowledgement requires submitted order");
                yield next(order, event, State.OPEN, order.filled());
            }
            case FILL -> {
                require(order.state() == State.OPEN || order.state() == State.PARTIAL,
                        "Fill requires an open or partially filled order");
                require(event.quantity() > 0 && event.quantity() <= order.openQuantity(),
                        "Fill must be positive and cannot exceed open quantity");
                long filled = order.filled() + event.quantity();
                yield next(order, event, filled == order.requested() ? State.FILLED : State.PARTIAL, filled);
            }
            case CANCEL -> {
                require(order.openQuantity() > 0, "Cancellation requires open quantity");
                yield next(order, event, State.CANCELLED, order.filled());
            }
            case REJECT -> {
                require(order.state() == State.SUBMITTED, "Rejection requires submitted order");
                yield next(order, event, State.REJECTED, 0);
            }
            case SUBMIT -> throw new IllegalStateException("Submit handled before transition");
        };
    }

    private static Order next(Order order, Event event, State state, long filled) {
        return new Order(state, order.requested(), filled, event.sequence());
    }

    private static void require(boolean valid, String reason) {
        if (!valid) throw new IllegalArgumentException(reason);
    }

    static Event parse(String line) {
        String[] fields = line.split(",", -1);
        require(fields.length == 5, "Expected five comma-separated fields");
        return new Event(fields[0], fields[1], Long.parseLong(fields[2]),
                         Type.valueOf(fields[3]), Long.parseLong(fields[4]));
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java OrderReplay <events.csv>");
            System.exit(2);
        }
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        require(!lines.isEmpty() && lines.get(0).equals("event_id,order_id,sequence,type,quantity"),
                "Unexpected event CSV header");
        Replay replay = new Replay();
        for (int i = 1; i < lines.size(); i++) {
            if (lines.get(i).isBlank()) continue;
            try {
                Event event = parse(lines.get(i));
                Decision decision = replay.apply(event);
                System.out.printf("%-9s %-9s %-10s %s%n", event.id(), event.orderId(),
                                  decision.outcome(), decision.reason());
            } catch (IllegalArgumentException invalid) {
                System.out.printf("Line %-4d REJECTED   %s%n", i + 1, invalid.getMessage());
            }
        }
        System.out.println("\nOrder      State       Requested  Filled  Open");
        replay.orders.forEach((id, order) -> System.out.printf("%-10s %-11s %9d %7d %5d%n",
                id, order.state(), order.requested(), order.filled(), order.openQuantity()));
    }
}
