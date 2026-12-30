`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

// clk_fast: period 32 ps, edges at 0 mod 8; clk_slow: period 320 ps, edges at
// 4 mod 8, so no clk_fast edge ever coincides with a clk_slow edge. data_out is
// compared 2 ps before every edge of either clock.
module stimulus_gen (
    input clk_fast,
    input clk_slow,
    output logic rst_n,
    output logic data_in
);
    // one-cycle data_in pulse, then a quiet gap of 'gap' fast cycles
    task automatic pulse(input int gap);
        @(posedge clk_fast); data_in <= 1'b1;
        @(posedge clk_fast); data_in <= 1'b0;
        repeat (gap) @(posedge clk_fast);
    endtask

    initial begin
        rst_n <= 1'b0; data_in <= 1'b0;     // non-blocking: seen by every always block
        repeat (3) @(posedge clk_slow);
        @(posedge clk_fast);
        #3 rst_n = 1'b1;
        repeat (25) @(posedge clk_fast);
        // pulses at every phase of clk_fast relative to clk_slow
        for (int k = 0; k < 20; k++) pulse(50 + k);
        repeat (80) pulse(45 + ($urandom % 60));
        pulse(13);
        #3 rst_n = 1'b0;          // asynchronous reset while a pulse is in flight
        repeat (25) @(posedge clk_fast);
        #3 rst_n = 1'b1;
        repeat (30) @(posedge clk_fast);
        repeat (30) pulse(45 + ($urandom % 60));
        repeat (40) @(posedge clk_fast);
        #1 $finish;
    end
endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_data_out;
        int errortime_data_out;

        int clocks;
    } stats;

    stats stats1;

    reg clk_fast = 0;
    reg clk_slow = 0;
    reg sample_tick = 0;

    initial begin
        #8;
        forever begin
            #14 sample_tick = ~sample_tick;
            #2  clk_fast = ~clk_fast;
        end
    end
    initial begin
        #12;
        forever begin
            #158 sample_tick = ~sample_tick;
            #2   clk_slow = ~clk_slow;
        end
    end

    logic rst_n;
    logic data_in;
    logic data_out_ref;
    logic data_out_dut;

    wire match_data_out = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));
    wire tb_match = match_data_out;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk_fast,
        .clk_slow,
        .rst_n,
        .data_in );

    RefModule good1 (
        .clk_fast,
        .clk_slow,
        .rst_n,
        .data_in,
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk_fast,
        .clk_slow,
        .rst_n,
        .data_in,
        .data_out(data_out_dut) );

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_data_out) begin
            if (stats1.errors_data_out == 0) stats1.errortime_data_out = $time;
            stats1.errors_data_out = stats1.errors_data_out + 1'b1;
        end
    end

    final begin
        if (stats1.errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", stats1.errors_data_out, stats1.errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #5000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
