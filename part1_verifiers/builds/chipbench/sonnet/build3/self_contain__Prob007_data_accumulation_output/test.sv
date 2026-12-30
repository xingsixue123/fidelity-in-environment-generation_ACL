`timescale 1ns/1ps
// Testbench: sum of every 4 accepted inputs, valid/ready on both sides, ready_a combinational (= !valid_b | ready_b).
// Reset type is not stated -> reset always spans >=1 clock edge; compare is masked until the first edge in reset.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5, 15, 25, ...

    reg        rst_n, valid_a, ready_b;
    reg  [7:0] data_in;
    wire       ready_a_ref, valid_b_ref, ready_a_dut, valid_b_dut;
    wire [9:0] data_out_ref, data_out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

    integer errors = 0, samples = 0;
    reg chk = 0, mask = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if ({ready_a_ref, valid_b_ref, data_out_ref} !== {ready_a_dut, valid_b_dut, data_out_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t valid_a=%b ready_b=%b data_in=%0d exp(ready_a,valid_b,data_out)=%b %b %0d got=%b %b %0d",
                                 $time, valid_a, ready_b, data_in, ready_a_ref, valid_b_ref, data_out_ref,
                                 ready_a_dut, valid_b_dut, data_out_dut);
                end
            end
        end
    end

    reg [31:0] rng = 32'h6C078965;
    function [31:0] rnd; input dummy; begin
        rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5);
        rnd = rng;
    end endfunction

    task tick; begin @(posedge clk); #2; end endtask                // -> posedge+2
    task put; input v; input [7:0] d; input rb; begin valid_a = v; data_in = d; ready_b = rb; tick; end endtask
    task do_reset; input integer ncyc; integer k; begin
        rst_n = 0; mask = 1;
        @(posedge clk); #1; mask = 0; #1;
        for (k = 1; k < ncyc; k = k + 1) begin valid_a = rnd(0) >> 4; data_in = rnd(0) >> 5; ready_b = rnd(0) >> 6; tick; end
        rst_n = 1;
    end endtask

    integer i, j, mode, pv, pr;
    reg [31:0] r;
    initial begin
        rst_n = 0; valid_a = 0; ready_b = 0; data_in = 0;
        #7; chk = 1;
        tick; tick;
        rst_n = 1;

        // ---- directed ----
        // full speed, both ready: no bubbles (ready_a must stay 1)
        for (i = 0; i < 40; i = i + 1) put(1'b1, 8'd1 + i[7:0] * 7, 1'b1);
        for (i = 0; i < 16; i = i + 1) put(1'b1, 8'hFF, 1'b1);           // max sums 1020
        put(1'b0, 8'h00, 1'b1); put(1'b0, 8'hAA, 1'b1);
        // output not taken: ready_a drops, data_out/valid_b hold, input ignored while stalled
        for (i = 0; i < 4; i = i + 1) put(1'b1, 8'd100 + i[7:0], 1'b0);
        for (i = 0; i < 6; i = i + 1) put(1'b1, 8'd200 + i[7:0], 1'b0);
        put(1'b1, 8'd9, 1'b1);                                            // accepted together with the output handshake
        put(1'b1, 8'd8, 1'b0); put(1'b1, 8'd7, 1'b0); put(1'b1, 8'd6, 1'b0); put(1'b1, 8'd5, 1'b0);   // 4 inputs -> second word waits
        put(1'b1, 8'd250, 1'b0); put(1'b1, 8'd251, 1'b0);
        put(1'b0, 8'd1, 1'b1); put(1'b0, 8'd2, 1'b0); put(1'b0, 8'd3, 1'b1);
        // ready_b pulses: comb ready_a must follow within the cycle
        for (i = 0; i < 12; i = i + 1) put(1'b1, 8'd33 * i[7:0], i[0]);
        for (i = 0; i < 12; i = i + 1) put(i % 3 != 2, 8'd17 * i[7:0] + 3, !i[1]);
        // valid_a low in between (partial sums keep their value; data_in ignored)
        for (i = 0; i < 24; i = i + 1) put(i % 2, 8'd250 - i[7:0], 1'b1);
        for (i = 0; i < 24; i = i + 1) put(i % 5 == 0, 8'd77 + i[7:0], 1'b0);
        for (i = 0; i < 24; i = i + 1) put(1'b0, 8'hFF, 1'b0);
        // reset in the middle of a group / while a result is pending / while stalled
        put(1'b1, 8'd10, 1'b1); put(1'b1, 8'd20, 1'b1); do_reset(1);
        for (i = 0; i < 9; i = i + 1) put(1'b1, 8'd30 + i[7:0], 1'b1);
        for (i = 0; i < 4; i = i + 1) put(1'b1, 8'd250, 1'b0);
        do_reset(2);
        for (i = 0; i < 9; i = i + 1) put(1'b1, 8'd50 + i[7:0], 1'b1);
        for (i = 0; i < 3; i = i + 1) put(1'b1, 8'd60, 1'b1);
        do_reset(3);
        for (i = 0; i < 9; i = i + 1) put(1'b1, 8'd70 + i[7:0], i[0]);
        put(1'b0, 8'd0, 1'b1); put(1'b0, 8'd0, 1'b1);

        // ---- random, with phases of different densities ----
        for (i = 0; i < 20000; i = i + 1) begin
            if (i % 400 == 0) begin pv = rnd(0) % 5; pr = rnd(0) % 5; end
            r = rnd(0);
            case (pv)
                0: valid_a = 1;
                1: valid_a = r[3:0] < 12;
                2: valid_a = r[3:0] < 8;
                3: valid_a = r[3:0] < 3;
                default: valid_a = r[7:6] != 0;
            endcase
            case (pr)
                0: ready_b = 1;
                1: ready_b = r[11:8] < 12;
                2: ready_b = r[11:8] < 8;
                3: ready_b = r[11:8] < 2;
                default: ready_b = (i / 7) % 2;
            endcase
            data_in = (r[15:12] == 0) ? 8'hFF : (r[15:12] == 1) ? 8'h00 : r[23:16];
            if (r[31:24] < 2) do_reset(1 + r[17:16] % 3);
            else tick;
        end
        valid_a = 0; ready_b = 1; run_idle;
        #1 $finish;
    end
    task run_idle; begin tick; tick; tick; ready_b = 0; tick; tick; end endtask

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
