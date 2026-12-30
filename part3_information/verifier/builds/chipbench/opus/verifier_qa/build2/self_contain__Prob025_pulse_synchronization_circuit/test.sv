`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk_fast = 1'b0;
    reg clk_slow = 1'b0;

    logic rst_n;
    logic data_in;
    wire data_out_ref;
    wire data_out_dut;

    task automatic pulses(input int n);
        repeat (n) begin
            @(posedge clk_fast) data_in <= 1'b1;
            @(posedge clk_fast) data_in <= 1'b0;
            repeat ($urandom_range(35, 80)) @(posedge clk_fast);
        end
    endtask

    RefModule good1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (errors_data_out == 0) errortime_data_out = $time;
            errors_data_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #49; do_sample(); #1 clk_fast = ~clk_fast; end end
    initial begin #23; forever begin #499; do_sample(); #1 clk_slow = ~clk_slow; end end

    initial begin
        rst_n = 1; data_in = 0;
        #1 rst_n = 0;
        repeat (3) @(posedge clk_slow);
        #7 rst_n = 1;
        repeat (30) @(posedge clk_fast);
        pulses(80);
        // asynchronous reset while a pulse is travelling through the synchroniser
        @(posedge clk_fast) data_in <= 1'b1;
        @(posedge clk_fast) data_in <= 1'b0;
        repeat (12) @(posedge clk_fast);
        #7 rst_n = 0;
        repeat (3) @(posedge clk_slow);
        #7 rst_n = 1;
        repeat (30) @(posedge clk_fast);
        pulses(40);
        repeat (50) @(posedge clk_fast);
        #1 $finish;
    end

    final begin
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
