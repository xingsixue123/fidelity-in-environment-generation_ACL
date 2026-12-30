`timescale 1 ps/1 ps

// Gaming machine billing.  Clock period 10; inputs change right after posedges;
// remain/yellow/red compared at every negedge and 1 unit before every posedge.
// Stimulus: charges of various sizes, draining to 0 in normal and boost mode
// (holding at 0, and at 1 in boost mode), mode switches around the warning
// thresholds (remain 0,1,2,9,10,11), charging during play (set has priority, no
// deduction), random traffic, asynchronous resets asserted between a posedge and
// the next negedge (outputs 0 at once) and short rst_n pulses.  The balance is
// kept below 1024 (10-bit overflow behaviour of remain + money is not tested).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n, set, boost;
    logic [9:0] money;
    wire  [9:0] remain_ref, remain_dut;
    wire        yellow_ref, yellow_dut, red_ref, red_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_m = 0, errortime_m = 0, errors_y = 0, errortime_y = 0, errors_r = 0, errortime_r = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
        .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
        .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    wire [11:0] all_ref = {remain_ref, yellow_ref, red_ref};
    wire [11:0] all_dut = {remain_dut, yellow_dut, red_dut};

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (all_ref !== (all_ref ^ all_dut ^ all_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref)) begin
            if (errors_m == 0) errortime_m = $time;
            errors_m++;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (errors_y == 0) errortime_y = $time;
            errors_y++;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (errors_r == 0) errortime_r = $time;
            errors_r++;
        end
    end

    // keep remain + money below 1024 (remain can only decrease otherwise)
    function automatic logic [9:0] cap(input int m);
        int lim;
        lim = 1000 - remain_ref;
        if (lim < 0) lim = 0;
        return (m > lim) ? lim : m;
    endfunction

    task automatic cyc(input logic s, input int m, input logic b);
        @(posedge clk) begin set <= s; money <= s ? cap(m) : m[9:0]; boost <= b; end
    endtask

    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) cyc($urandom, $urandom_range(0, 50), $urandom);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0; set = 0; boost = 0; money = 0;
        #23 rst_n = 1'b1;
        // empty machine in both modes
        repeat (4) cyc(0, 0, 0);
        repeat (4) cyc(0, 0, 1);
        repeat (2) cyc(0, 0, 0);
        // charge 12, drain in normal mode through 10, 9, ... 1, 0, hold
        cyc(1, 12, 0);
        repeat (16) cyc(0, 0, 0);
        // charge 13, drain in boost mode: 13, 11, 9, ..., 1, hold at 1, then normal -> 0
        cyc(1, 13, 1);
        repeat (10) cyc(0, 0, 1);
        repeat (3) cyc(0, 0, 0);
        // charge 1 and 2 with boost
        cyc(1, 1, 1); repeat (3) cyc(0, 0, 1); cyc(0, 0, 0); cyc(0, 0, 1);
        cyc(1, 2, 1); repeat (3) cyc(0, 0, 1); cyc(0, 0, 0);
        // charging while boost is high: no deduction in that cycle
        cyc(1, 5, 1); cyc(1, 5, 1); cyc(1, 0, 0); cyc(0, 0, 1); cyc(1, 3, 0);
        // money while set is low is ignored
        repeat (5) cyc(0, $urandom_range(0, 1023), $urandom);
        // alternate modes near the thresholds
        cyc(1, 11, 0);
        repeat (14) cyc(0, 0, $urandom);
        repeat (6) begin
            cyc(1, $urandom_range(0, 3), $urandom);
            repeat ($urandom_range(1, 5)) cyc(0, 0, $urandom);
        end
        // big charges
        cyc(1, 500, 0); cyc(1, 400, 1); repeat (20) cyc(0, 0, 1);
        // resets
        async_reset(2);
        cyc(1, 20, 0); repeat (5) cyc(0, 0, 1);
        async_reset(0);
        cyc(1, 7, 0); repeat (3) cyc(0, 0, 0);
        short_pulse();
        repeat (3) cyc(0, 0, 1);
        cyc(1, 5, 1); repeat (2) cyc(0, 0, 0);
        short_pulse();
        repeat (3) cyc(0, 0, 0);
        // random traffic, mostly small balances
        repeat (4000) begin
            int r;
            r = $urandom_range(0, 999);
            if (r < 3) async_reset($urandom_range(0, 3));
            else if (r < 6) short_pulse();
            else if (r < 80) cyc(1, $urandom_range(0, 12), $urandom);
            else if (r < 90) cyc(1, $urandom_range(0, 200), $urandom);
            else if (r < 500) cyc(0, $urandom_range(0, 1023), boost);
            else cyc(0, $urandom_range(0, 1023), $urandom);
        end
        repeat (5) cyc(0, 0, 0);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors_m) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errors_m, errortime_m);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errors_y) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_y, errortime_y);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_r) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_r, errortime_r);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
