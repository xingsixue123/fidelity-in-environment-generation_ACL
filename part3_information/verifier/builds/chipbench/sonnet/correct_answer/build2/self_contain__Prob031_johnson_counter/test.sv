`timescale 1ns/1ps
// Testbench: 4-bit Johnson counter, async active-low reset.
// Per-cycle timeline (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    wire [3:0] q_ref, q_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .Q(q_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .Q(q_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (q_ref !== q_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b : ref Q=%b dut Q=%b", $time, rst_n, q_ref, q_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] rs = 32'hDEADBEEF;
    task automatic rnd;
        reg [31:0] x;
        begin
            x = rs; x = x ^ (x << 13); x = x ^ (x >> 17); x = x ^ (x << 5); rs = x;
        end
    endtask

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask

    integer i;
    initial begin
        rst_n = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        step(40);                           // five full periods
        // reset in every phase of the sequence (mid-cycle, asynchronous)
        for (i = 0; i < 20; i = i + 1) begin
            step(i % 9 + 1);
            rst_n = 1'b0; step(1 + (i % 2));
            rst_n = 1'b1; step(10);
        end
        // reset glitch that contains no clock edge
        for (i = 0; i < 9; i = i + 1) begin
            step(i + 1);
            rst_n = 1'b0; #1; rst_n = 1'b1;
            step(9);
        end
        // random section
        for (i = 0; i < 3000; i = i + 1) begin
            rnd;
            rst_n = ~(rs[31:25] == 7'd0);
            step(1);
        end
        rst_n = 1'b1;
        step(20);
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
