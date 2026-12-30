`timescale 1ns/1ps
// Testbench: 2-stage pipelined 4-bit unsigned multiplier, async active-low reset clearing the pipeline.
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] out_ref, out_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(out_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (out_ref !== out_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d : ref=%0d dut=%0d", $time, rst_n, mul_a, mul_b, out_ref, out_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'h0BADF00D;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    task automatic apply(input [3:0] a, input [3:0] b);
        begin mul_a = a; mul_b = b; step(1); end
    endtask

    integer i, j;
    initial begin
        rst_n = 1'b0; mul_a = 4'd9; mul_b = 4'd13;      // nonzero inputs during reset must not leak out
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(3);
        rst_n = 1'b1;
        // corner cases, back to back
        apply(4'd0, 4'd0); apply(4'd15, 4'd15); apply(4'd15, 4'd0); apply(4'd0, 4'd15);
        apply(4'd1, 4'd1); apply(4'd15, 4'd1); apply(4'd1, 4'd15); apply(4'd8, 4'd8);
        apply(4'd7, 4'd9); apply(4'd5, 4'd5); apply(4'd10, 4'd6); apply(4'd2, 4'd2);
        apply(4'd0, 4'd0); apply(4'd0, 4'd0); apply(4'd0, 4'd0);
        // single operation followed by idle zeros (shows exact latency)
        for (i = 1; i < 16; i = i + 3) begin
            apply(i[3:0], 4'd13 - i[3:0] + 4'd1); apply(4'd0, 4'd0); apply(4'd0, 4'd0); apply(4'd0, 4'd0);
        end
        // exhaustive: every operand pair, one per cycle
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 16; j = j + 1)
                apply(i[3:0], j[3:0]);
        // reversed exhaustive order
        for (i = 15; i >= 0; i = i - 1)
            for (j = 0; j < 16; j = j + 1)
                apply(j[3:0], i[3:0]);
        // asynchronous reset in the middle of a cycle while the pipeline is full
        for (i = 0; i < 8; i = i + 1) begin
            apply(4'd15, 4'd15 - i[3:0]); apply(4'd14, 4'd7 + i[3:0]); apply(4'd13, 4'd11);
            if (i % 2) begin
                rst_n = 1'b0; apply(4'd15, 4'd15); apply(4'd15, 4'd15);   // inputs keep changing during reset
                rst_n = 1'b1;
            end else begin
                rst_n = 1'b0; step(1);
                rst_n = 1'b1;
            end
            apply(4'd9, 4'd9); apply(4'd3, 4'd5); apply(4'd0, 4'd0); apply(4'd12, 4'd11);
            step(3);
        end
        // reset pulse that contains no clock edge, pipeline full of non-zero data
        for (i = 0; i < 6; i = i + 1) begin
            apply(4'd15, 4'd14); apply(4'd13, 4'd12); apply(4'd11, 4'd10);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            apply(4'd0, 4'd0); apply(4'd0, 4'd0); apply(4'd0, 4'd0);
            apply(i[3:0] + 4'd5, 4'd3); step(3);
        end
        // random section
        for (i = 0; i < 4000; i = i + 1) begin
            rnd;
            mul_a = rs[3:0];
            mul_b = rs[7:4];
            rst_n = ~(rs[31:24] == 8'd0);
            step(1);
        end
        rst_n = 1'b1;
        step(6);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
