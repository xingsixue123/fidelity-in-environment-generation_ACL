`timescale 1ns/1ps
// Testbench: 24-bit -> 128-bit width converter (outputs after the 6th / 11th / 16th valid input, registered).
// rst_n is an asynchronous active-low reset.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg          rst_n, valid_in;
    reg  [23:0]  data_in;
    wire         valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref, data_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_ref), .data_out(data_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                     .valid_out(valid_out_dut), .data_out(data_out_dut));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({valid_out_ref, data_out_ref} !== {valid_out_dut, data_out_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b valid_in=%b data_in=%h\n   exp valid=%b data=%h\n   got valid=%b data=%h",
                                 $time, rst_n, valid_in, data_in, valid_out_ref, data_out_ref, valid_out_dut, data_out_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h3C6EF372;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    function [23:0] rnd24; input dummy; reg [31:0] t; begin t = rnd(0); rnd24 = t[23:0]; end endfunction
    task put; input v; input [23:0] d; begin valid_in = v; data_in = d; tick; end endtask
    task putr; input v; begin put(v, rnd24(0)); end endtask
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask   // async; total 7ns so it ends before the next clock edge
    task rst_cycles; input integer ncyc; integer k; begin
        rst_n = 0;
        for (k = 0; k < ncyc; k = k + 1) begin valid_in = rnd(0) >> 3; data_in = rnd(0); tick; end
        rst_n = 1;
    end endtask

    integer i, j, dens;
    reg [31:0] r;
    initial begin
        rst_n = 0; valid_in = 0; data_in = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        // 48 consecutive inputs = 3 full output rounds, distinct recognisable data
        for (i = 0; i < 48; i = i + 1) put(1'b1, {i[7:0] + 8'd1, 8'hA5 ^ i[7:0], ~i[7:0]});
        put(1'b0, 24'hFFFFFF);
        for (i = 0; i < 16; i = i + 1) put(1'b1, 24'hFFFFFF);
        for (i = 0; i < 16; i = i + 1) put(1'b1, 24'h000000);
        for (i = 0; i < 16; i = i + 1) put(1'b1, i[0] ? 24'hAAAAAA : 24'h555555);
        // gaps between inputs (valid low) and data garbage on invalid cycles
        for (i = 0; i < 40; i = i + 1) begin put(1'b1, {i[7:0], i[7:0] + 8'd3, 8'h81}); putr(1'b0); end
        for (i = 0; i < 40; i = i + 1) begin put(1'b1, {i[7:0], 8'hC3, i[7:0] + 8'd9}); putr(1'b0); putr(1'b0); end
        // one-hot data to see exact bit placement
        for (j = 0; j < 3; j = j + 1) for (i = 0; i < 16; i = i + 1) put(1'b1, 24'h1 << ((i * 5 + j) % 24));
        // reset in the middle of a round (various counts), async pulses and edge-spanning resets
        for (j = 1; j < 16; j = j + 1) begin
            for (i = 0; i < j; i = i + 1) put(1'b1, rnd24(0));
            if (j % 2) rst_pulse(1 + j % 6); else rst_cycles(1 + j % 3);
            for (i = 0; i < 32; i = i + 1) putr(1'b1);
        end
        // reset exactly when valid_out is high and data_out is non-zero
        for (i = 0; i < 6; i = i + 1) putr(1'b1);
        rst_pulse(3); putr(1'b0); putr(1'b0);
        for (i = 0; i < 11; i = i + 1) putr(1'b1);
        rst_cycles(1); putr(1'b0);
        for (i = 0; i < 16; i = i + 1) putr(1'b1);
        rst_pulse(2); putr(1'b0);
        // valid_in high while reset is released
        valid_in = 1; rst_cycles(2); for (i = 0; i < 20; i = i + 1) putr(1'b1);

        // ---- random ----
        for (i = 0; i < 20000; i = i + 1) begin
            if (i % 300 == 0) dens = rnd(0) % 5;
            r = rnd(0);
            case (dens)
                0: valid_in = 1;
                1: valid_in = r[3:0] < 12;
                2: valid_in = r[3:0] < 8;
                3: valid_in = r[3:0] < 3;
                default: valid_in = r[1:0] != 0;
            endcase
            data_in = rnd(0);
            if (r[31:24] < 2) begin
                if (r[20]) rst_pulse(1 + r[23:21] % 6); else rst_cycles(1 + r[22:21] % 3);
                tick;
            end else tick;
        end
        valid_in = 0; tick; tick; tick;
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
