import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;

import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.TreeSet;
import java.util.regex.Pattern;

/**
 * Spark version of the skills workload: for each skill in skills.txt, the number of postings that
 * mention it (one count per posting). Same word-boundary rule as src/workload.py. The input is the
 * cleaned text, one posting per line (made by prep_input.py), so results match the reference hash.
 * Args: <input path> <skills file> <partitions> <output csv>
 */
public class SkillCount {
    public static void main(String[] a) throws Exception {
        long t0 = System.nanoTime();
        String input = a[0];
        String skillsFile = a[1];
        int parts = Integer.parseInt(a[2]);
        String outCsv = a[3];

        TreeSet<String> set = new TreeSet<String>();
        for (String line : Files.readAllLines(Paths.get(skillsFile), StandardCharsets.UTF_8)) {
            if (line.trim().isEmpty() || line.startsWith("#")) continue;
            set.add(line.trim().toLowerCase(Locale.ROOT));
        }
        final String[] sk = new ArrayList<String>(set).toArray(new String[0]);

        JavaSparkContext sc = new JavaSparkContext(new SparkConf().setAppName("SkillCount"));
        double ctx = (System.nanoTime() - t0) / 1e9;

        long t1 = System.nanoTime();
        JavaRDD<String> lines = sc.textFile(input, parts);
        int[] totals = lines.mapPartitions(it -> {
            Pattern[] ps = new Pattern[sk.length];
            for (int i = 0; i < sk.length; i++) {
                ps[i] = Pattern.compile("(?<![a-z0-9+#])" + Pattern.quote(sk[i]) + "(?![a-z0-9+#])");
            }
            int[] c = new int[sk.length];
            while (it.hasNext()) {
                String t = it.next();
                for (int i = 0; i < sk.length; i++) {
                    if (ps[i].matcher(t).find()) c[i]++;
                }
            }
            return Collections.singletonList(c).iterator();
        }).reduce((x, y) -> {
            int[] r = new int[x.length];
            for (int i = 0; i < x.length; i++) r[i] = x[i] + y[i];
            return r;
        });
        double job = (System.nanoTime() - t1) / 1e9;

        List<Integer> idx = new ArrayList<Integer>();
        for (int i = 0; i < sk.length; i++) idx.add(i);
        final int[] tot = totals;
        Collections.sort(idx, (p, q) -> tot[p] != tot[q] ? Integer.compare(tot[q], tot[p]) : sk[p].compareTo(sk[q]));
        try (PrintWriter w = new PrintWriter(outCsv, "UTF-8")) {
            w.print("skill,count\n");
            for (int i : idx) w.print(sk[i] + "," + tot[i] + "\n");
        }
        System.out.println(String.format(Locale.ROOT, "RESULT ctx_init_s=%.3f job_s=%.3f", ctx, job));
        sc.stop();
    }
}
