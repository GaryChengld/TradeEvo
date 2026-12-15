package com.tradeevo.market;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/** Close-confirmed swings over an ordered bar stream. Use a new instance for each independent series. */
public final class CausalSwings {
    public enum Direction { NONE, UP, DOWN }
    public enum Kind { HIGH, LOW }
    public record Pivot(Kind kind, double price, int index, Instant occurrence,
                        int confirmationIndex, Instant confirmation) {}
    private record Extreme(double price, int index) {}

    private final double threshold;
    private final List<Ohlc> bars = new ArrayList<>();
    private final List<Pivot> pivots = new ArrayList<>();
    private Direction direction = Direction.NONE;
    private Extreme high;
    private Extreme low;

    public CausalSwings(double threshold) {
        if (!(threshold > 0) || !Double.isFinite(threshold)) {
            throw new IllegalArgumentException("Reversal threshold must be finite and positive");
        }
        this.threshold = threshold;
    }

    public Direction direction() {
        return direction;
    }

    public List<Pivot> pivots() {
        return List.copyOf(pivots);
    }

    public int size() {
        return bars.size();
    }

    public void append(Ohlc bar) {
        if (!bars.isEmpty() && !bar.end().isAfter(bars.getLast().end())) {
            throw new IllegalArgumentException("Bar ends must be strictly increasing");
        }
        bars.add(bar);
        int index = bars.size() - 1;
        if (direction != Direction.DOWN && (high == null || bar.high() > high.price())) {
            high = new Extreme(bar.high(), index);
        }
        if (direction != Direction.UP && (low == null || bar.low() < low.price())) {
            low = new Extreme(bar.low(), index);
        }

        boolean up = direction != Direction.UP && bar.close() >= low.price() + threshold;
        boolean down = direction != Direction.DOWN && bar.close() <= high.price() - threshold;
        if (up && down) {
            if (low.index() < high.index()) {
                emit(Kind.LOW, low, index);
                turn(Kind.HIGH, high, index);
            } else if (high.index() < low.index()) {
                emit(Kind.HIGH, high, index);
                turn(Kind.LOW, low, index);
            }
        } else if (up) {
            turn(Kind.LOW, low, index);
        } else if (down) {
            turn(Kind.HIGH, high, index);
        }
    }

    private void emit(Kind kind, Extreme extreme, int confirmation) {
        pivots.add(new Pivot(kind, extreme.price(), extreme.index(), bars.get(extreme.index()).end(),
                confirmation, bars.get(confirmation).end()));
    }

    private void turn(Kind kind, Extreme extreme, int confirmation) {
        emit(kind, extreme, confirmation);
        if (kind == Kind.LOW) {
            direction = Direction.UP;
            high = reset(Kind.HIGH, extreme.index(), confirmation);
        } else {
            direction = Direction.DOWN;
            low = reset(Kind.LOW, extreme.index(), confirmation);
        }
    }

    private Extreme reset(Kind kind, int pivot, int confirmation) {
        if (pivot == confirmation) {
            return new Extreme(bars.get(confirmation).close(), confirmation);
        }
        Extreme best = new Extreme(value(kind, bars.get(pivot + 1)), pivot + 1);
        for (int i = pivot + 2; i <= confirmation; i++) {
            double price = value(kind, bars.get(i));
            if (kind == Kind.HIGH ? price > best.price() : price < best.price()) {
                best = new Extreme(price, i);
            }
        }
        return best;
    }

    private static double value(Kind kind, Ohlc bar) {
        return kind == Kind.HIGH ? bar.high() : bar.low();
    }
}
