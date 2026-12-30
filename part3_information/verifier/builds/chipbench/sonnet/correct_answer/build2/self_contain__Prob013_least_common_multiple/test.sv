`timescale 1ns/1ps
// Testbench: LCM/GCD calculator. Per cycle (rel. to posedge): +2 sample A, +3 stimulus, +7 sample B.
// Choices (see DECISIONS):
//  * A and B are always non-zero when vld_in is applied (zero operands are unspecified); vld_in is a single-cycle pulse;
//    a new operation is only started a few cycles after the previous result pulse (busy-time behaviour is unspecified);
//    A/B carry random garbage in all cycles without vld_in (they are only valid together with vld_in).
//  * vld_out is compared in every sample (exact cycle: the reduction is one subtraction per clock and the result/valid pulse
//    comes one dedicated Finish cycle after the cycle in which A==B is detected); lcm_out/mcd_out are compared only while the
//    reference's vld_out is 1 (value between results is unspecified).
//  * The reset kind is not stated: sample B skipped in the cycle where rst_n is asserted, reset spans >= 1 clock edge,
//    no reset pulses without clock edge.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [7:0] A, B;
    reg        vld_in;
    wire [15:0] lcm_r, lcm_d;
    wire [7:0]  mcd_r, mcd_d;
    wire        vld_r, vld_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vld_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vld_d));

    integer errors  = 0;
    integer samples = 0;
    integer nres    = 0;
    reg     chk_en  = 1'b0;
    reg     mask_b  = 1'b0;

    task automatic check(input isb);
        reg [23:0] vr, vd;
        begin
            if (chk_en && !(isb && mask_b)) begin
                samples = samples + 1;
                vr = (vld_r === 1'b1) ? {lcm_r, mcd_r} : 24'd0;
                vd = (vld_r === 1'b1) ? {lcm_d, mcd_d} : 24'd0;
                if ({vld_r, vr} !== {vld_d, vd}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t A=%0d B=%0d vld_in=%b ref(v,lcm,gcd)=%b %0d %0d dut=%b %0d %0d", $time, A, B, vld_in,
                                 vld_r, lcm_r, mcd_r, vld_d, lcm_d, mcd_d);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check(1'b0); end
    always @(negedge clk) begin #2; check(1'b1); end
    always @(posedge clk) if (chk_en && vld_r === 1'b1) nres = nres + 1;

    reg [31:0] rs = 32'h13579BDF;
    function [31:0] rnd(input integer d);
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; mask_b = 1'b0; end
    endtask

    task automatic garbage;
        reg [31:0] t;
        begin t = rnd(0); A = t[7:0]; B = t[15:8]; end
    endtask

    task automatic idle(input integer n);
        integer q;
        begin
            vld_in = 1'b0;
            for (q = 0; q < n; q = q + 1) begin garbage; step(1); end
        end
    endtask

    // start an operation (single-cycle vld_in pulse)
    task automatic start(input [7:0] a, input [7:0] b);
        begin
            vld_in = 1'b1; A = a; B = b; step(1);
            vld_in = 1'b0; garbage;
        end
    endtask

    // complete operation: pulse, wait for the reference result, then idle gap
    task automatic op(input [7:0] a, input [7:0] b, input integer gap);
        integer t;
        begin
            start(a, b);
            t = 0;
            while (vld_r !== 1'b1 && t < 800) begin garbage; step(1); t = t + 1; end
            garbage; step(1);
            idle(3 + gap);
        end
    endtask

    // operation aborted by an asynchronously asserted reset after k cycles
    task automatic op_abort(input [7:0] a, input [7:0] b, input integer k, input integer edges);
        begin
            start(a, b);
            idle(k);
            mask_b = 1'b1;
            rst_n = 1'b0;
            garbage; vld_in = rnd(0) & 1;          // inputs during reset: ignored
            step(edges);
            vld_in = 1'b0;
            rst_n = 1'b1;
            idle(5);
        end
    endtask

    integer i, r, a8, b8;
    reg [31:0] tt;
    initial begin
        rst_n = 1'b0; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        idle(3);
        // directed operations
        op(8'd12, 8'd18, 0);   op(8'd18, 8'd12, 1);   op(8'd1, 8'd1, 0);     op(8'd7, 8'd7, 2);
        op(8'd255, 8'd255, 0); op(8'd255, 8'd1, 0);   op(8'd1, 8'd255, 0);   op(8'd254, 8'd255, 0);
        op(8'd255, 8'd254, 0); op(8'd128, 8'd64, 0);  op(8'd64, 8'd128, 0);  op(8'd2, 8'd3, 0);
        op(8'd3, 8'd2, 0);     op(8'd100, 8'd75, 0);  op(8'd17, 8'd51, 0);   op(8'd51, 8'd17, 0);
        op(8'd97, 8'd89, 0);   op(8'd250, 8'd125, 0); op(8'd6, 8'd4, 0);     op(8'd240, 8'd180, 0);
        op(8'd200, 8'd100, 0); op(8'd255, 8'd85, 0);  op(8'd85, 8'd255, 0);  op(8'd221, 8'd187, 0);
        op(8'd16, 8'd16, 0);   op(8'd15, 8'd10, 0);   op(8'd36, 8'd24, 0);   op(8'd2, 8'd2, 0);
        op(8'd1, 8'd2, 0);     op(8'd2, 8'd1, 0);     op(8'd1, 8'd3, 0);     op(8'd5, 8'd1, 0);
        op(8'd253, 8'd251, 0); op(8'd128, 8'd255, 0); op(8'd255, 8'd128, 0); op(8'd192, 8'd96, 0);
        op(8'd13, 8'd169, 0);  op(8'd169, 8'd13, 0);  op(8'd143, 8'd91, 0);  op(8'd210, 8'd150, 0);
        // back-to-back operations with minimal gap
        for (i = 0; i < 12; i = i + 1) op(8'd20 + i, 8'd35 + 2 * i, 0);
        // aborted operations: reset at different phases of the computation, with 1..3 edges of reset
        op_abort(8'd100, 8'd30, 0, 1);
        op_abort(8'd100, 8'd30, 1, 1);
        op_abort(8'd100, 8'd30, 2, 2);
        op_abort(8'd100, 8'd30, 3, 1);
        op_abort(8'd100, 8'd30, 5, 3);
        op_abort(8'd12,  8'd18, 4, 1);       // around detection / finish cycle
        op_abort(8'd12,  8'd18, 5, 1);
        op_abort(8'd12,  8'd18, 6, 1);
        op_abort(8'd12,  8'd18, 7, 2);
        op_abort(8'd7,   8'd7,  1, 1);
        op_abort(8'd7,   8'd7,  2, 1);
        op_abort(8'd7,   8'd7,  3, 1);
        op_abort(8'd255, 8'd1, 100, 1);
        op(8'd12, 8'd18, 0); op(8'd9, 8'd6, 0);
        // operation started right when reset is released
        mask_b = 1'b1; rst_n = 1'b0; vld_in = 1'b0; step(2);
        rst_n = 1'b1; vld_in = 1'b1; A = 8'd45; B = 8'd30; step(1);
        vld_in = 1'b0; garbage;
        begin : wait_blk
            integer t;
            t = 0;
            while (vld_r !== 1'b1 && t < 800) begin garbage; step(1); t = t + 1; end
            step(1); idle(4);
        end
        // reset while idle, with vld_in high and valid operands during reset
        mask_b = 1'b1; rst_n = 1'b0; vld_in = 1'b1; A = 8'd9; B = 8'd6; step(2);
        vld_in = 1'b0; rst_n = 1'b1; idle(6);
        op(8'd9, 8'd6, 0);
        // random operations (some with small operands, some with large, some sharing a factor)
        for (i = 0; i < 420; i = i + 1) begin
            tt = rnd(0);
            r  = rnd(0) % 8;
            a8 = tt[7:0]; b8 = tt[15:8];
            case (r)
                0: begin a8 = 1 + (tt[7:0] % 16); b8 = 1 + (tt[15:8] % 16); end
                1: begin a8 = 1 + (tt[7:0] % 15); b8 = a8 * (1 + (tt[15:8] % 17)); end
                2: begin b8 = 1 + (tt[7:0] % 15); a8 = b8 * (1 + (tt[15:8] % 17)); end
                3: begin a8 = 1 + (tt[7:0] % 60); b8 = 1 + (tt[15:8] % 60); end
                default: ;
            endcase
            if (a8 == 0) a8 = 1;
            if (b8 == 0) b8 = 1;
            if (a8 > 255) a8 = 255;
            if (b8 > 255) b8 = 255;
            if ((rnd(0) % 40) == 0) op_abort(a8, b8, rnd(0) % 12, 1 + rnd(0) % 2);
            else op(a8, b8, rnd(0) % 4);
        end
        idle(5);
        if (nres < 100) $display("NOTE: only %0d results seen", nres);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
