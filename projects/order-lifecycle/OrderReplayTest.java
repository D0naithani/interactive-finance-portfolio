public final class OrderReplayTest {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        var replay = new OrderReplay.Replay();
        var applied = OrderReplay.Outcome.APPLIED;
        var rejected = OrderReplay.Outcome.REJECTED;
        var duplicate = OrderReplay.Outcome.DUPLICATE;
        check(replay.apply(OrderReplay.parse("E1,A,1,SUBMIT,100")).outcome() == applied, "submit");
        check(replay.apply(OrderReplay.parse("E2,A,2,FILL,40")).outcome() == rejected, "fill before ack");
        check(replay.apply(OrderReplay.parse("E3,A,2,ACK,0")).outcome() == applied, "ack");
        check(replay.apply(OrderReplay.parse("E2,A,2,FILL,40")).outcome() == duplicate, "retry of rejected event");
        var fill = OrderReplay.parse("E4,A,3,FILL,40");
        check(replay.apply(fill).outcome() == applied, "partial fill");
        check(replay.apply(fill).outcome() == duplicate, "identical retry");
        check(replay.apply(OrderReplay.parse("E4,A,3,FILL,41")).outcome() == rejected, "ID conflict");
        check(replay.apply(OrderReplay.parse("E5,A,2,FILL,1")).outcome() == rejected, "stale event");
        var before = replay.order("A");
        check(replay.apply(OrderReplay.parse("E6,A,4,FILL,61")).outcome() == rejected, "overfill");
        check(replay.order("A").equals(before), "rejected event preserves order state");
        check(replay.apply(OrderReplay.parse("E7,A,4,CANCEL,0")).outcome() == applied, "cancel remainder");
        check(replay.order("A").filled() == 40 && replay.order("A").openQuantity() == 0, "keeps fills after cancel");
        check(replay.apply(OrderReplay.parse("E8,A,5,FILL,1")).outcome() == rejected, "late fill");
        check(replay.apply(OrderReplay.parse("E9,B,1,SUBMIT,80")).outcome() == applied, "independent order");
        check(replay.apply(OrderReplay.parse("E10,B,2,ACK,0")).outcome() == applied, "ack second order");
        check(replay.apply(OrderReplay.parse("E11,B,3,FILL,80")).outcome() == applied, "exact fill");
        check(replay.order("B").state() == OrderReplay.State.FILLED, "fully filled state");
        check(replay.apply(OrderReplay.parse("E12,B,4,CANCEL,0")).outcome() == rejected, "cancel after full fill");
        System.out.println("Order replay: 18 checks passed.");
    }
}
