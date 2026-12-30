`timescale 1ns/1ps
// Testbench: min-of-three with 2-cycle latency and asynchronous active-low reset.
// Outputs are compared at every x.5 ns (stimulus and clock edges are on integer times, resets at x.25).
module tb;
    reg        clk = 0;
    reg        rst_n;
    reg  [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;

    always #5 clk = ~clk;      // posedges at 5, 15, 25, ...

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (d_ref !== d_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d c=%0d exp d=%0d got d=%0d",
                                 $time, rst_n, a, b, c, d_ref, d_dut);
                end
            end
        end
    end

    // deterministic pseudo random numbers
    reg [31:0] lfsr = 32'hC0FFEE11;
    function [31:0] rnd(input dummy);
        begin
            lfsr = lfsr ^ (lfsr << 13);
            lfsr = lfsr ^ (lfsr >> 17);
            lfsr = lfsr ^ (lfsr << 5);
            rnd  = lfsr;
        end
    endfunction

    // one clock cycle: wait for posedge, then drive new data 2 ns later
    task drive(input [7:0] va, input [7:0] vb, input [7:0] vc);
        begin
            @(posedge clk); #2;
            a = va; b = vb; c = vc;
        end
    endtask

    task rand_cycle;
        reg [31:0] r;
        begin
            r = rnd(0);
            case (r[31:30])
                2'd0: drive(r[7:0], r[15:8], r[23:16]);
                2'd1: drive(r[7:0], r[7:0] ^ {7'd0, r[8]}, r[23:16]);       // near-equal values
                2'd2: drive(r[2:0], r[10:8], r[18:16]);                      // small values (ties)
                default: drive(8'hFF - r[2:0], 8'h00 + r[10:8], r[23:16]);  // extremes
            endcase
        end
    endtask

    // asynchronous reset pulse asserted/released at x.25 ns (never on a clock edge)
    task reset_pulse(input integer off_after_posedge, input integer low_ns);
        begin
            @(posedge clk); #off_after_posedge; #0.25;
            rst_n = 0;
            #low_ns;
            rst_n = 1;
        end
    endtask

    integer i, j;
    initial begin
        rst_n = 1; a = 0; b = 0; c = 0;
        #3.25 rst_n = 0;            // first (asynchronous) reset
        #1 chk = 1;
        repeat (3) drive(8'd7, 8'd9, 8'd11);
        @(posedge clk); #2.25;
        rst_n = 1;

        // all six orderings, with and without ties
        for (i = 0; i < 8; i = i + 1) begin
            drive(8'd10, 8'd20, 8'd30);
            drive(8'd10, 8'd30, 8'd20);
            drive(8'd20, 8'd10, 8'd30);
            drive(8'd20, 8'd30, 8'd10);
            drive(8'd30, 8'd10, 8'd20);
            drive(8'd30, 8'd20, 8'd10);
            drive(8'd5,  8'd5,  8'd5);
            drive(8'd5,  8'd5,  8'd9);
            drive(8'd5,  8'd9,  8'd5);
            drive(8'd9,  8'd5,  8'd5);
            drive(8'd0,  8'd255, 8'd128);
            drive(8'd255, 8'd0,  8'd128);
            drive(8'd255, 8'd255, 8'd0);
            drive(8'd128, 8'd127, 8'd129);
        end
        // one-input-change-at-a-time sweeps (every input must matter)
        for (i = 0; i < 256; i = i + 7) begin
            drive(i[7:0], 8'd100, 8'd150);
            drive(8'd100, i[7:0], 8'd150);
            drive(8'd100, 8'd150, i[7:0]);
            drive(8'd200, 8'd180, i[7:0]);
            drive(i[7:0], 8'd180, 8'd200);
            drive(8'd180, i[7:0], 8'd200);
        end
        // random with the data held steady to expose latency
        for (i = 0; i < 400; i = i + 1) rand_cycle;

        // reset episodes of different shapes in the middle of operation
        for (j = 0; j < 40; j = j + 1) begin
            for (i = 0; i < 6 + (j % 5); i = i + 1) rand_cycle;
            case (j % 5)
                0: reset_pulse(1, 3);        // short pulse mid-cycle, no clock edge inside it
                1: reset_pulse(3, 4);        // spans the negedge
                2: reset_pulse(4, 12);       // spans one posedge
                3: reset_pulse(2, 26);       // spans two or three posedges
                default: reset_pulse(6, 2);
            endcase
            // right after release the outputs must stay 0 for the first edge(s): keep data non-zero
            for (i = 0; i < 1 + (j % 4); i = i + 1) drive(8'd200 + j[2:0], 8'd100 + i[3:0], 8'd150);
            for (i = 0; i < 5; i = i + 1) rand_cycle;
        end
        // reset held for many cycles with changing inputs, release between clock edges
        @(posedge clk); #2.25 rst_n = 0;
        for (i = 0; i < 6; i = i + 1) rand_cycle;
        @(posedge clk); #2.25 rst_n = 1;
        for (i = 0; i < 30; i = i + 1) rand_cycle;
        for (i = 0; i < 3000; i = i + 1) rand_cycle;
        @(posedge clk); #8;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
