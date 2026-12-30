`timescale 1ns/1ps
// Testbench: 8-bit -> 12-bit converter, groups of three bytes -> two 12-bit words (registered outputs, 1-cycle pulses).
// rst_n is an asynchronous active-low reset; the first input after reset starts a new group.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg         rst_n, valid_in;
    reg  [7:0]  data_in;
    wire        valid_out_ref, valid_out_dut;
    wire [11:0] data_out_ref, data_out_dut;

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
                        $display("MISMATCH t=%0t rst_n=%b valid_in=%b data_in=%h exp(valid,data)=%b %h got=%b %h",
                                 $time, rst_n, valid_in, data_in, valid_out_ref, data_out_ref, valid_out_dut, data_out_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h510E527F;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction
    function [7:0] rnd8; input dummy; reg [31:0] t; begin t = rnd(0); rnd8 = t[15:8]; end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task put; input v; input [7:0] d; begin valid_in = v; data_in = d; tick; end endtask
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask   // async; total 7ns so it ends before the next clock edge
    task rst_cycles; input integer ncyc; integer k; begin
        rst_n = 0;
        for (k = 0; k < ncyc; k = k + 1) begin valid_in = rnd(0) >> 3; data_in = rnd8(0); tick; end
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
        put(1'b1, 8'hAB); put(1'b1, 8'hCD); put(1'b1, 8'hEF); put(1'b0, 8'h11);     // AB C / D EF
        put(1'b1, 8'h12); put(1'b1, 8'h34); put(1'b1, 8'h56); put(1'b1, 8'h78); put(1'b1, 8'h9A); put(1'b1, 8'hBC);
        put(1'b0, 8'hFF); put(1'b0, 8'h00);
        // only one input of a group -> nothing until the second
        put(1'b1, 8'h99); put(1'b0, 8'h12); put(1'b0, 8'h13); put(1'b0, 8'h14); put(1'b1, 8'h5A); put(1'b0, 8'h00); put(1'b1, 8'hC3); put(1'b0, 8'h01);
        // two full rounds with every byte value as the first / second / third byte
        for (i = 0; i < 256; i = i + 1) begin put(1'b1, i[7:0]); put(1'b1, ~i[7:0]); put(1'b1, i[7:0] ^ 8'h5A); end
        for (i = 0; i < 256; i = i + 1) begin put(1'b1, 8'h00); put(1'b1, i[7:0]); put(1'b1, 8'hFF); end
        for (i = 0; i < 256; i = i + 1) begin put(1'b1, 8'hFF); put(1'b0, 8'hEE); put(1'b1, i[7:0]); put(1'b0, 8'h33); put(1'b1, 8'h00); end
        // reset in each phase of the group
        for (j = 0; j < 3; j = j + 1) begin
            for (i = 0; i < j; i = i + 1) put(1'b1, 8'h80 + i[7:0]);
            rst_pulse(1 + 2 * j);
            put(1'b1, 8'h11); put(1'b1, 8'h22); put(1'b1, 8'h33); put(1'b1, 8'h44); put(1'b0, 8'h55);
            for (i = 0; i < j; i = i + 1) put(1'b1, 8'h90 + i[7:0]);
            rst_cycles(1 + j);
            put(1'b1, 8'hA1); put(1'b1, 8'hB2); put(1'b1, 8'hC3); put(1'b1, 8'hD4); put(1'b1, 8'hE5); put(1'b1, 8'hF6); put(1'b0, 8'h00);
        end
        // reset while valid_out is high and data_out non-zero
        put(1'b1, 8'hFF); put(1'b1, 8'hFF); rst_pulse(2); put(1'b0, 8'h00); put(1'b1, 8'h12); put(1'b1, 8'h34); put(1'b1, 8'h56);
        put(1'b1, 8'hFF); put(1'b1, 8'hFF); put(1'b1, 8'hFF); rst_pulse(5); put(1'b0, 8'h00);
        put(1'b1, 8'hFF); put(1'b1, 8'hFF); put(1'b1, 8'hFF); rst_cycles(1); put(1'b0, 8'h00);
        // valid_in held high across the reset; inputs during reset are ignored
        valid_in = 1; data_in = 8'h77; rst_cycles(3); put(1'b1, 8'h01); put(1'b1, 8'h02); put(1'b1, 8'h03); put(1'b1, 8'h04); put(1'b0, 8'h00);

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
            data_in = rnd8(0);
            if (r[31:24] < 3) begin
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
