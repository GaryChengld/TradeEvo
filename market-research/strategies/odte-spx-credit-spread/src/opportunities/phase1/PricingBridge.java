import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.time.LocalTime;
import java.util.HashMap;
import java.util.Map;

import com.tradeevo.pricing.BlackScholes;
import com.tradeevo.pricing.BlackScholesParams;
import com.tradeevo.pricing.OptionType;
import com.tradeevo.pricing.TimeParams;
import com.tradeevo.pricing.ZeroDteOptionPricer;

/** Batch transport to the existing calculator. Inputs and outputs are ordered CSV rows. */
public final class PricingBridge {
    private PricingBridge() {
    }

    public static void main(String[] args) throws Exception {
        try (BufferedReader input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.US_ASCII));
                PrintWriter output = new PrintWriter(System.out)) {
            String[] header = input.readLine().split(",");
            LocalTime expiry = LocalTime.ofSecondOfDay(Integer.parseInt(header[1]));
            TimeParams time = new TimeParams(LocalTime.ofSecondOfDay(Integer.parseInt(header[0])), expiry,
                    Integer.parseInt(header[2]), Integer.parseInt(header[3]));
            double[] params = new double[10];
            for (int i = 0; i < params.length; i++) {
                params[i] = Double.parseDouble(header[i + 4]);
            }
            Map<Double, ZeroDteOptionPricer> models = new HashMap<>();
            String line;
            while ((line = input.readLine()) != null) {
                String[] row = line.split(",");
                LocalTime now = LocalTime.ofSecondOfDay(Integer.parseInt(row[0]));
                double spot = Double.parseDouble(row[1]);
                double vix = Double.parseDouble(row[2]);
                double strike = Double.parseDouble(row[3]);
                OptionType option = OptionType.valueOf(row[4]);
                double factor = Double.parseDouble(row[5]);
                double price;
                if (!now.isBefore(expiry)) {
                    price = BlackScholes.price(spot, strike, 0, 0, params[8], params[9], option);
                } else {
                    ZeroDteOptionPricer pricer = models.computeIfAbsent(factor, scale ->
                            new ZeroDteOptionPricer(time, new BlackScholesParams(params[0] * scale, params[1],
                                    params[2], params[3], params[4], params[5], params[6], params[7], params[8],
                                    params[9])));
                    price = pricer.price(spot, strike, vix, now, option);
                }
                output.println(price);
            }
            if (output.checkError()) {
                throw new IllegalStateException("pricing pipe write failed");
            }
        }
    }
}
