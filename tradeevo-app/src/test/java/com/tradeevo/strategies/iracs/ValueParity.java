package com.tradeevo.strategies.iracs;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Independent synthetic parity oracle for IRACS directional paths and rank selection. */
public final class ValueParity {
    private record Path(int index, double bp) {}

    private static String label(String[] fields) {
        if (fields[2].equals("closed")) {
            return "NOT_APPLICABLE\t-";
        }
        if (fields[2].equals("-")) {
            return "UNKNOWN\t-";
        }
        BigDecimal anchor = new BigDecimal(fields[2]);
        BigDecimal peak = BigDecimal.ZERO;
        int valid = 0;
        for (int i = 3; i < fields.length; i++) {
            if (!fields[i].equals("-")) {
                BigDecimal price = new BigDecimal(fields[i]);
                peak = peak.max(fields[1].equals("CCS") ? price.subtract(anchor) : anchor.subtract(price));
                valid++;
            }
        }
        if (valid == 0) {
            return "UNKNOWN\t-";
        }
        String state = valid == fields.length - 3 ? "COMPLETE" : "PARTIAL";
        return state + "\t" + peak.stripTrailingZeros().toPlainString();
    }

    private static String quantile(String[] fields) {
        int level = Integer.parseInt(fields[1]);
        List<Path> paths = new ArrayList<>();
        for (int i = 2; i < fields.length; i++) {
            if (fields[i].equals("-")) {
                return "ERROR\tINCOMPLETE_SELECTED_PATH";
            }
            String[] parts = fields[i].split("/");
            double q = (Double.parseDouble(parts[0]) / Double.parseDouble(parts[1])) * 10000;
            paths.add(new Path(i - 2, q));
        }
        paths.sort(Comparator.comparingDouble(Path::bp));
        int rank = (level * (paths.size() + 1) + 99) / 100;
        if (rank > paths.size()) {
            return "UNKNOWN\t" + rank;
        }
        Path selected = paths.get(rank - 1);
        return "SUPPORTED\t" + rank + "\t" + selected.index()
                + "\t" + Long.toUnsignedString(Double.doubleToRawLongBits(selected.bp()), 16);
    }

    public static void main(String[] args) throws Exception {
        try (var input = new BufferedReader(new InputStreamReader(System.in))) {
            for (String line = input.readLine(); line != null; line = input.readLine()) {
                String[] fields = line.split("\t");
                System.out.println(fields[0].equals("L") ? label(fields) : quantile(fields));
            }
        }
    }
}
