`timescale 1ns/1ps
// Testbench for the 2-stage pipelined 4x4 unsigned multiplier with active-low ASYNCHRONOUS reset.
// Clock period 20 (posedge at 10, 30, ...; negedge at 20, 40, ...). Inputs change at the negedge N; reset also at
// P+3 / P+6 / N+8 (between clock edges). Samples per cycle: N+2, N+9, P+1 (+ after mid-cycle reset events).
// Exact latency (2 edges) is checked by streaming changing operands every cycle; the whole pipeline must be
// held at 0 by reset; after release the product of the operands of the first edge appears after the second edge
// (the output of the first edge after a reset is not compared, see ph below).
// Comparison starts after the first clock edge with rst_n low.
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] r_out, d_out;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(r_out));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(d_out));

    integer errors  = 0;
    integer samples = 0;
    reg armed = 1'b0;

    // Post-reset transient: the prompt only fixes mul_out = 0 while reset is active and the exact latency of
    // inputs sampled after the reset. What emerges at the FIRST clock edge after reset release (whether the
    // intermediate stage was cleared by reset or kept/refilled) is left open, so mul_out is not compared between
    // the first and the second clock edge after a reset (ph == 2).
    //   ph: 0 normal, 1 reset active / released but no edge yet, 2 after first edge following the reset
    reg [1:0] ph = 2'd1;
    always @(negedge rst_n) ph = 2'd1;
    always @(posedge clk) begin
        if (rst_n === 1'b0)    ph = 2'd1;
        else if (ph == 2'd1)   ph = 2'd2;
        else if (ph == 2'd2)   ph = 2'd0;
    end

    task automatic chk;
        begin
            if (armed && ph != 2'd2) begin
                samples = samples + 1;
                if (r_out !== d_out) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d exp=%0d got=%0d", $time, rst_n, mul_a, mul_b, r_out, d_out);
                end
            end
        end
    endtask

    // mid: 0 none; 1 assert rst_n at P+3 (stays low); 2 assert at P+3, release at P+6; 3 release at P+3;
    //      5 release at N+8 (before edge); 6 assert at N+8 (before edge)
    task automatic cyc(input integer mid);
        begin
            #2 chk;
            if (mid == 5)      begin #6 rst_n = 1'b1; #1 chk; end
            else if (mid == 6) begin #6 rst_n = 1'b0; #1 chk; end
            else               begin #7 chk; end
            @(posedge clk);
            #1 chk;
            case (mid)
                1: begin #2 rst_n = 1'b0; #1 chk; end
                2: begin #2 rst_n = 1'b0; #1 chk; #2 rst_n = 1'b1; #1 chk; end
                3: begin #2 rst_n = 1'b1; #1 chk; end
                default: ;
            endcase
            @(negedge clk);
        end
    endtask

    task automatic st(input [3:0] a, input [3:0] b, input rn, input integer mid);
        begin
            mul_a = a; mul_b = b; rst_n = rn;
            cyc(mid);
        end
    endtask

    integer i, j, k, s;
    integer seed = 32'h32323232;
    reg [31:0] r;
    reg [7:0] v;

    initial begin
        rst_n = 1'b1; mul_a = 4'd15; mul_b = 4'd15;
        #3 rst_n = 1'b0;                // real falling edge of rst_n before the first clock edge (t=10)
        @(posedge clk);
        #1 armed = 1'b1;
        @(negedge clk);
        // reset phase with non-zero operands (they must not leak out after release)
        st(4'd15, 4'd15, 0, 0);
        st(4'd9,  4'd7,  0, 0);
        st(4'd15, 4'd15, 0, 0);
        // after release: constant operands, then pipeline drain with zeros
        for (i = 0; i < 6; i = i + 1) st(4'd13, 4'd11, 1, 0);
        for (i = 0; i < 4; i = i + 1) st(4'd0, 4'd0, 1, 0);
        // streaming: every (a,b) back-to-back, a fastest, then b fastest, then permuted order
        for (i = 0; i < 256; i = i + 1) st(i[3:0], i[7:4], 1, 0);
        for (i = 0; i < 256; i = i + 1) st(i[7:4], i[3:0], 1, 0);
        for (i = 0; i < 256; i = i + 1) begin v = (i * 149 + 31); st(v[3:0], v[7:4], 1, 0); end
        for (i = 0; i < 256; i = i + 1) begin v = (i * 85 + 3);  st(v[7:4], v[3:0], 1, 0); end
        // isolated single operations between zeros (latency exactly 2, result lasts exactly one cycle)
        for (i = 0; i < 16; i = i + 1) begin
            st(4'd0, 4'd0, 1, 0);
            st(4'd0, 4'd0, 1, 0);
            st(i[3:0], 4'd15 - i[3:0], 1, 0);
            st(4'd0, 4'd0, 1, 0);
            st(4'd0, 4'd0, 1, 0);
            st(4'd0, 4'd0, 1, 0);
        end
        // single-bit / extreme operands
        for (i = 0; i < 4; i = i + 1)
            for (j = 0; j < 4; j = j + 1) begin
                st(4'd1 << i, 4'd1 << j, 1, 0);
                st(4'd15, 4'd1 << j, 1, 0);
                st(4'd1 << i, 4'd15, 1, 0);
                st(4'd15, 4'd15, 1, 0);
            end
        // held operands (same value for several cycles), then change
        for (i = 0; i < 20; i = i + 1) begin
            r = $random(seed);
            st(r[3:0], r[7:4], 1, 0); st(r[3:0], r[7:4], 1, 0); st(r[3:0], r[7:4], 1, 0);
        end
        // reset while the pipeline is full: asynchronous assert between edges, hold 1..3 edges, release in various ways
        for (s = 0; s < 24; s = s + 1) begin
            r = $random(seed);
            st(4'd15, 4'd15 - s[3:0], 1, 0);
            st(4'd14, 4'd13, 1, 0);
            st(4'd12, 4'd11, 1, 0);
            st(4'd10, 4'd9, 1, (s % 3 == 0) ? 1 : (s % 3 == 1) ? 6 : 0);     // reset asserted P+3 / before the edge / at N
            case (s % 4)
                0: begin st(4'd7, 4'd7, 0, 0);  st(4'd6, 4'd15, 1, 0); end
                1: begin st(4'd7, 4'd7, 0, 3);  st(4'd6, 4'd15, 1, 0); end
                2: begin st(4'd7, 4'd7, 0, 5);  st(4'd6, 4'd15, 1, 0); end
                3: begin st(4'd7, 4'd7, 0, 0);  st(4'd5, 4'd5, 0, 0); st(4'd6, 4'd15, 1, 0); end
            endcase
            for (i = 0; i < 5; i = i + 1) begin r = $random(seed); st(r[3:0], r[7:4], 1, 0); end
        end
        // reset with the rst_n set low at the negedge while operands are non-zero (stage 1 must be cleared too)
        for (s = 0; s < 8; s = s + 1) begin
            st(4'd15, 4'd15, 1, 0);
            st(4'd15, 4'd15, 0, 0);
            st(4'd15, 4'd15, 1, 0);
            st(4'd15, 4'd15, 1, 0);
            st(4'd15, 4'd15, 1, 0);
        end
        // pulse between clock edges (no clock edge while rst_n is low): pipeline must still be flushed
        for (s = 0; s < 16; s = s + 1) begin
            st(4'd15, 4'd15 - s[3:0], 1, 0);
            st(4'd13, 4'd9, 1, 0);
            st(4'd11, 4'd14, 1, 2);
            st(4'd15, 4'd15, 1, 0);
            st(4'd3, 4'd3, 1, 0);
            st(4'd5, 4'd2, 1, 0);
            st(4'd5, 4'd2, 1, 0);
        end
        // alternating reset every other cycle
        for (i = 0; i < 24; i = i + 1) begin
            st(4'd15, 4'd14, i[0], 0);
        end
        // random with occasional resets of all kinds
        for (k = 0; k < 6000; k = k + 1) begin
            r = $random(seed);
            j = 0;
            if (r[11:8] == 4'd0) begin
                case (r[14:12])
                    3'd0: j = 1; 3'd1: j = 2; 3'd2: j = 3; 3'd3: j = 5; 3'd4: j = 6; default: j = 0;
                endcase
            end
            st((r[17:16] == 2'd0) ? 4'd15 : r[3:0], (r[19:18] == 2'd0) ? 4'd15 : r[7:4], r[23:20] != 4'd0, j);
        end
        for (i = 0; i < 4; i = i + 1) st(4'd0, 4'd0, 1, 0);
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
