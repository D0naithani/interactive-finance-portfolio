# Order Lifecycle Replay

A Java 17 command-line project that replays fictional order events and explains why a state transition was accepted or rejected. The public Pre-Trade Control Lab checks an order before simulated routing. This project follows subsequent order events.

```sh
javac -d build OrderReplay.java OrderReplayTest.java
java -cp build OrderReplay sample.csv
java -cp build OrderReplayTest
```

The sample includes partial and full fills, exchange rejection, a cancelled remainder, an overfill and both an identical retry and a conflicting event ID. A rejected transition leaves the order's quantities and accepted sequence intact. Every well-formed event ID is reserved on first review, so replaying a rejected event does not apply it later. Submit and fill events carry whole units. Other events use zero quantity.

Rows are processed in file order. Each order's accepted sequence must strictly increase. The model supports one in-memory replay and a constrained, unquoted CSV schema. All events are synthetic.
