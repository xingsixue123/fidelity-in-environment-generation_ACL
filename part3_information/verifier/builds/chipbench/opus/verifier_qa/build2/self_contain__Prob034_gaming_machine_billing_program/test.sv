`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [9:0] money;
    logic set;
    logic boost;
    wire [9:0] remain_ref;
    wire [9:0] remain_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire red_ref;
    wire red_dut;

    task automatic traffic(input int n, input int pset, input int pboost, input int maxm);
        repeat (n) @(posedge clk) begin
            set <= ($urandom_range(0, 99) < pset);
            money <= $urandom_range(0, maxm);
            if ($urandom_range(0, 99) < 10) boost <= ($urandom_range(0, 99) < pboost);
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_remain = 0;
    int errortime_remain = 0;
    int errors_yellow = 0;
    int errortime_yellow = 0;
    int errors_red = 0;
    int errortime_red = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (remain_ref !== (remain_ref ^ remain_dut ^ remain_ref)) begin
            if (errors_remain == 0) errortime_remain = $time;
            errors_remain++;
            mm = 1;
        end
        if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
            if (errors_yellow == 0) errortime_yellow = $time;
            errors_yellow++;
            mm = 1;
        end
        if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
            if (errors_red == 0) errortime_red = $time;
            errors_red++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; money = 0; set = 0; boost = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin set <= 1; money <= 10'd50; end
        @(posedge clk) set <= 0;
        #2 rst_n = 1;
        repeat (3) @(posedge clk);
        // charge 15, run down in normal mode to 0 and stay
        @(posedge clk) begin set <= 1; money <= 10'd15; end
        @(posedge clk) set <= 0;
        repeat (20) @(posedge clk);
        // charge 13, boost mode down to 1 and stay; switch modes near the end
        @(posedge clk) begin set <= 1; money <= 10'd13; boost <= 1; end
        @(posedge clk) set <= 0;
        repeat (9) @(posedge clk);
        @(posedge clk) boost <= 0;
        @(posedge clk) boost <= 1;
        repeat (4) @(posedge clk);
        @(posedge clk) boost <= 0;
        repeat (3) @(posedge clk);
        // overflow wraps modulo 1024
        @(posedge clk) begin set <= 1; money <= 10'd1000; end
        @(posedge clk) begin set <= 1; money <= 10'd100; end
        @(posedge clk) begin set <= 0; end
        traffic(300, 10, 50, 30);
        traffic(300, 20, 30, 1023);
        traffic(300, 5, 80, 12);
        // asynchronous reset in mid-run
        @(posedge clk) begin set <= 1; money <= 10'd8; end
        @(posedge clk) set <= 0;
        #2 rst_n = 0;
        repeat (2) @(posedge clk) begin set <= 1; money <= $urandom; end
        @(posedge clk) set <= 0;
        #2 rst_n = 1;
        traffic(200, 10, 50, 20);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_remain) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "remain", errors_remain, errortime_remain);
        else $display("Hint: Output '%s' has no mismatches.", "remain");
        if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
