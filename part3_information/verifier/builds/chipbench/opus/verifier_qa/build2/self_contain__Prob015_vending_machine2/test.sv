`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic d1;
    logic d2;
    logic sel;
    wire out1_ref;
    wire out1_dut;
    wire out2_ref;
    wire out2_dut;
    wire out3_ref;
    wire out3_dut;

    task automatic traffic(input int n, input int p1, input int p2, input int ps);
        repeat (n) @(posedge clk) begin
            d1 <= ($urandom_range(0, 99) < p1);
            d2 <= ($urandom_range(0, 99) < p2);
            if ($urandom_range(0, 99) < ps) sel <= ~sel;
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_out1 = 0;
    int errortime_out1 = 0;
    int errors_out2 = 0;
    int errortime_out2 = 0;
    int errors_out3 = 0;
    int errortime_out3 = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref)) begin
            if (errors_out1 == 0) errortime_out1 = $time;
            errors_out1++;
            mm = 1;
        end
        if (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref)) begin
            if (errors_out2 == 0) errortime_out2 = $time;
            errors_out2++;
            mm = 1;
        end
        if (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref)) begin
            if (errors_out3 == 0) errortime_out3 = $time;
            errors_out3++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; d1 = 0; d2 = 0; sel = 0;
        #1 rst = 0;
        repeat (2) @(posedge clk) begin d1 <= 1; d2 <= 1; end
        #2 rst = 1;
        // directed: 0.5 x3 -> beverage 1 exactly; 1 + 1 -> beverage 1 + change; beverage 2 with 2.5 and 3.0
        @(posedge clk) begin d1 <= 1; d2 <= 0; sel <= 0; end
        repeat (3) @(posedge clk);
        @(posedge clk) begin d1 <= 0; d2 <= 1; end
        repeat (2) @(posedge clk);
        @(posedge clk) begin d1 <= 0; d2 <= 0; sel <= 1; end
        @(posedge clk) begin d2 <= 1; end
        @(posedge clk) begin d2 <= 1; end
        @(posedge clk) begin d2 <= 0; d1 <= 1; end
        @(posedge clk) begin d2 <= 0; d1 <= 0; end
        repeat (2) @(posedge clk);
        @(posedge clk) begin d2 <= 1; d1 <= 1; end        // both high: only 0.5 counts
        repeat (6) @(posedge clk);
        @(posedge clk) begin d1 <= 0; d2 <= 0; end
        // switch sel while the amount is between the two prices
        @(posedge clk) begin d2 <= 1; sel <= 1; end
        @(posedge clk) begin d2 <= 1; end
        @(posedge clk) begin d2 <= 0; d1 <= 0; end
        @(posedge clk) begin sel <= 0; end
        repeat (3) @(posedge clk);
        traffic(300, 30, 30, 20);
        traffic(300, 50, 50, 5);
        traffic(200, 10, 60, 50);
        // asynchronous reset with money inserted
        @(posedge clk) begin d1 <= 0; d2 <= 1; sel <= 1; end
        @(posedge clk) begin d2 <= 0; end
        #2 rst = 0;
        repeat (2) @(posedge clk) begin d1 <= 1; d2 <= 1; end
        @(negedge clk); #2 rst = 1;
        traffic(200, 40, 40, 20);
        // short reset pulse that does not span a rising edge: the amount must be cleared at once
        @(posedge clk) begin d1 <= 0; d2 <= 1; sel <= 1; end
        @(posedge clk) begin d1 <= 1; d2 <= 0; end
        @(posedge clk) begin d1 <= 0; d2 <= 0; end
        #2 rst = 0;
        #4 rst = 1;
        repeat (3) @(posedge clk);
        @(posedge clk) begin d1 <= 0; d2 <= 1; sel <= 0; end
        @(posedge clk) begin d2 <= 0; end
        #2 rst = 0;
        @(negedge clk); #2 rst = 1;
        repeat (3) @(posedge clk);
        // reset during a dispensing cycle
        @(posedge clk) begin d1 <= 0; d2 <= 1; sel <= 0; end
        @(posedge clk) begin d2 <= 1; end
        @(posedge clk) begin d2 <= 0; end
        #2 rst = 0;
        @(negedge clk); #2 rst = 1;
        traffic(100, 40, 40, 20);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errors_out1, errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errors_out2, errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errors_out3, errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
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
