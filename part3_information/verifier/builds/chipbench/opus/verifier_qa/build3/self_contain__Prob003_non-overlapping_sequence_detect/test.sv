`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic data
);

    task automatic grp(input logic [5:0] v);
        for (int i = 5; i >= 0; i--) begin @(posedge clk); data <= v[i]; end
    endtask

    initial begin

        rst_n <= 1'b0; data <= 1'b0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        // the first bit is sampled at the first rising edge after release
        grp(6'b011100);
        grp(6'b011100);
        grp(6'b111100);      // first bit wrong
        grp(6'b011101);      // last bit wrong
        grp(6'b001100);
        grp(6'b011100);
        grp(6'b010111);
        grp(6'b100000);
        grp(6'b011100);
        grp(6'b000000);
        grp(6'b011110);
        grp(6'b011100);
        for (int k = 0; k < 6; k++) grp(6'b011100 ^ (6'b1 << k));
        repeat (120) begin
            if ($urandom % 2) grp(6'b011100);
            else grp($urandom);
        end
        grp(6'b011100);
        @(posedge clk); data <= 1'b0;
        @(posedge clk); data <= 1'b1;
        #2 rst_n = 1'b0;                        // reset in the middle of a group
        @(posedge clk); data <= 1'b1;
        @(posedge clk); data <= 1'b0;
        #2 rst_n = 1'b1;
        grp(6'b011100);
        grp(6'b011100);
        grp(6'b011000);
        repeat (40) begin
            if ($urandom % 2) grp(6'b011100);
            else grp($urandom);
        end
        @(posedge clk); data <= 1'b0;
        repeat (3) @(posedge clk);
        #1 $finish;
    end

endmodule

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int errors_match;
        int errortime_match;
        int errors_not_match;
        int errortime_not_match;

        int clocks;
    } stats;

    stats stats1;

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic data;
    logic match_ref;
    logic match_dut;
    logic not_match_ref;
    logic not_match_dut;

    wire match_match = (match_ref === (match_ref ^ match_dut ^ match_ref));
    wire match_not_match = (not_match_ref === (not_match_ref ^ not_match_dut ^ not_match_ref));
    wire tb_match = match_match & match_not_match;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .data );

    RefModule good1 (
        .clk,
        .rst_n,
        .data,
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .data,
        .match(match_dut),
        .not_match(not_match_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_match) begin
            if (stats1.errors_match == 0) stats1.errortime_match = $time;
            stats1.errors_match = stats1.errors_match + 1'b1;
        end
        if (!match_not_match) begin
            if (stats1.errors_not_match == 0) stats1.errortime_not_match = $time;
            stats1.errors_not_match = stats1.errors_not_match + 1'b1;
        end
    end

    final begin
        if (stats1.errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", stats1.errors_match, stats1.errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (stats1.errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", stats1.errors_not_match, stats1.errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
