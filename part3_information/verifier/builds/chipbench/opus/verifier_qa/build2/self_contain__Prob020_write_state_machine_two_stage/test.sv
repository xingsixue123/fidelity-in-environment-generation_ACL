`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic data;
    wire flag_ref;
    wire flag_dut;

    task automatic bits(input int n, input int p1);
        repeat (n) @(posedge clk) data <= ($urandom_range(0, 99) < p1);
    endtask

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_flag = 0;
    int errortime_flag = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
            if (errors_flag == 0) errortime_flag = $time;
            errors_flag++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; data = 0;
        #1 rst = 0;
        repeat (2) @(posedge clk) data <= 1;
        #2 rst = 1;
        bits(200, 50);
        bits(200, 80);
        bits(100, 20);
        // asynchronous reset while in S4
        repeat (4) @(posedge clk) data <= 1;
        @(posedge clk) data <= 0;
        #2 rst = 0;
        repeat (2) @(posedge clk) data <= 1;
        @(negedge clk); #2 rst = 1;
        bits(200, 60);
        // short reset pulses that do not span a rising edge (state must return to S0 at once)
        repeat (3) @(posedge clk) data <= 1;
        @(posedge clk) data <= 0;
        #2 rst = 0;
        #4 rst = 1;
        repeat (6) @(posedge clk) data <= 1;
        @(posedge clk) data <= 0;
        #2 rst = 0;
        #4 rst = 1;
        bits(60, 60);
        #1 $finish;
    end

    final begin
        if (errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors_flag, errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
