`timescale 1ns/1ps
// Testbench: serial-to-parallel (6 bits), async active-low reset, valid/ready on the input side.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg        rst_n, valid_a, data_a;
    wire       ready_a_ref, valid_b_ref, ready_a_dut, valid_b_dut;
    wire [5:0] data_b_ref, data_b_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({ready_a_ref, valid_b_ref, data_b_ref} !== {ready_a_dut, valid_b_dut, data_b_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b valid_a=%b data_a=%b exp(ready,valid,data)=%b %b %b got=%b %b %b",
                                 $time, rst_n, valid_a, data_a, ready_a_ref, valid_b_ref, data_b_ref,
                                 ready_a_dut, valid_b_dut, data_b_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'hA5A5F00D;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task put; input v; input d; begin valid_a = v; data_a = d; tick; end endtask
    task sendbits; input [15:0] val; input integer n; integer k;     // valid bits, MSB-of-vector first in time
        begin for (k = n - 1; k >= 0; k = k - 1) put(1'b1, val[k]); end
    endtask
    task idle; input integer n; integer k; begin for (k = 0; k < n; k = k + 1) put(1'b0, rnd(0) >> 6); end endtask
    task rst_pulse; input integer w; begin rst_n = 0; #(w); rst_n = 1; #(7 - w); end endtask   // async; total 7ns so it ends before the next clock edge
    task rst_cycles; input integer ncyc; integer k; begin
        rst_n = 0;
        for (k = 0; k < ncyc; k = k + 1) begin valid_a = rnd(0) >> 3; data_a = rnd(0) >> 9; tick; end
        rst_n = 1;
    end endtask

    integer i, j, dens;
    reg [31:0] r;
    initial begin
        rst_n = 0; valid_a = 0; data_a = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;                                   // valid_a stays 0 for a while
        idle(3);

        // ---- directed ----
        sendbits(6'b100101, 6); idle(2);             // data_a is sent first-bit-first -> data_b bit0 = first bit
        sendbits(6'b111111, 6);
        sendbits(6'b000000, 6);
        sendbits(6'b000001, 6); sendbits(6'b100000, 6); sendbits(6'b010101, 6); sendbits(6'b101010, 6);
        sendbits(12'b100101_011010, 12); idle(1);
        // bit-by-bit with gaps; the data on invalid cycles must be ignored
        for (i = 0; i < 6; i = i + 1) begin put(1'b0, 1'b1); put(1'b1, i[0]); put(1'b0, 1'b0); put(1'b0, 1'b1); end
        idle(4);
        // every 6-bit word value, back to back
        for (i = 0; i < 64; i = i + 1) sendbits(i[5:0], 6);
        // every word value, with an idle cycle after each bit
        for (i = 0; i < 64; i = i + 1) for (j = 0; j < 6; j = j + 1) begin put(1'b1, i[j]); idle(1 + (i + j) % 2); end
        // reset in the middle of a word: partial word discarded
        for (i = 1; i < 6; i = i + 1) begin
            sendbits(6'b111111, i); rst_cycles(1 + i % 3); idle(i % 2);
            sendbits(6'b000000, 6); sendbits(6'b101101, 6); idle(2);
        end
        // async pulse (no clock edge) in the middle of a word
        for (i = 1; i < 6; i = i + 1) begin
            sendbits(6'b111111, i); rst_pulse(1 + i % 5); idle(1);
            sendbits(6'b000000, 6); sendbits(6'b110011, 6); idle(2);
        end
        // reset while valid_b / data_b are non-zero: must clear at once
        sendbits(6'b111111, 6); rst_pulse(2); idle(3);
        sendbits(6'b101011, 6); rst_pulse(5); idle(3);
        sendbits(6'b101011, 6); rst_cycles(1); idle(3);
        // first edges after reset release with valid_a held high: first bit(s) presented while ready_a==0 are lost
        for (i = 0; i < 8; i = i + 1) begin
            sendbits(6'b1, 2 + i % 3); rst_n = 0; #(1 + i % 5); valid_a = 1; data_a = 1; #(1); rst_n = 1;   // async clear + release mid-cycle
            tick;                                                        // first edge after release: ready_a rises
            for (j = 0; j < 14; j = j + 1) put(1'b1, (j + i) % 3 == 0);
            idle(2);
        end
        for (i = 0; i < 6; i = i + 1) begin
            valid_a = 1; data_a = 1; rst_cycles(1 + i % 3);
            for (j = 0; j < 12; j = j + 1) put(1'b1, (j * (i + 1)) % 5 < 2);
            idle(2);
        end
        // release exactly when valid_a toggles
        valid_a = 0; rst_cycles(2); put(1'b1, 1'b1); put(1'b1, 1'b0); sendbits(6'b110010, 6); idle(2);

        // ---- random ----
        for (i = 0; i < 20000; i = i + 1) begin
            if (i % 500 == 0) dens = rnd(0) % 4;
            r = rnd(0);
            case (dens)
                0: valid_a = 1;                      // continuous
                1: valid_a = r[3:0] < 10;
                2: valid_a = r[3:0] < 4;
                default: valid_a = r[1:0] != 0;
            endcase
            data_a = r[9];
            if (r[23:16] < 3) begin
                case (r[26:24])
                    0, 1: begin rst_n = 0; #(1 + r[29:27] % 6); rst_n = 1; #(1); end
                    2, 3: begin rst_n = 0; #(1 + r[29:27] % 6); rst_n = 1; #(1 + r[29:27] % 6); end
                    default: rst_cycles(1 + r[28:27] % 3);
                endcase
                tick;
            end else tick;
        end
        idle(8);
        #1 $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
