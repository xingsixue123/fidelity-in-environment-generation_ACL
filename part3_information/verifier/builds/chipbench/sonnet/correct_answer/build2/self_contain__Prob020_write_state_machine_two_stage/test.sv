`timescale 1ns/1ps
// Testbench: two-stage Moore FSM (S0..S4), asynchronous active-low reset.
// Timeline per cycle (rel. to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst, data;
    wire f_ref, f_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(f_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(f_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (f_ref !== f_dut) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH t=%0t rst=%b data=%b ref=%b dut=%b", $time, rst, data, f_ref, f_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] seed = 32'hC0FFEE11;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask
    task automatic feed(input integer nones, input v);   // nones cycles of data=v
        begin data = v; step(nones); end
    endtask

    integer i, j, k;
    reg [31:0] r;
    initial begin
        data = 0;
        rst = 1'b1; #1 rst = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(1);
        rst = 1'b1;
        // ---- directed: walk through the states
        feed(3, 0);
        feed(1, 1); feed(1, 0); feed(1, 0); feed(1, 1); feed(1, 1); feed(1, 0); feed(1, 1);   // S1,S1,S1,S2,S3,S3,S4
        feed(1, 0);                                       // S4 -> S0
        feed(1, 1); feed(1, 1); feed(1, 1); feed(1, 1);   // S4
        feed(1, 1); feed(1, 1); feed(1, 1); feed(1, 1); feed(1, 1); feed(1, 1);   // S4 -> S1 -> S2 -> S3 -> S4 -> S1
        feed(4, 0); feed(8, 1); feed(3, 0);
        // ---- asynchronous reset in every state, mid-cycle (flag must clear at once)
        for (i = 0; i < 6; i = i + 1) begin
            rst = 1'b0; data = 0; step(1); rst = 1'b1; step(1);
            for (j = 0; j < i; j = j + 1) feed(1, 1);       // go to state min(i,4) (i=5 -> S1 via S4)
            data = i[0]; step(0);
            rst = 1'b0; step(1); rst = 1'b1;
            data = 1; step(6);
            data = 0; step(2);
        end
        // ---- short reset pulses (no clock edge inside) in S4, S3, S2, S1
        for (i = 4; i >= 1; i = i - 1) begin
            rst = 1'b0; step(1); rst = 1'b1; data = 1; step(i);
            rst = 1'b0; #1; rst = 1'b1;
            data = 1; step(i + 1);
            data = 0; step(2);
        end
        // reset pulse exactly while flag=1, data=0 / data=1 held
        rst = 1'b0; step(1); rst = 1'b1; data = 1; step(4);
        rst = 1'b0; #2; rst = 1'b1; data = 1; step(1); step(4); data = 0; step(2);
        // ---- exhaustive: all 12-bit input sequences from reset (reset held for one edge between sequences)
        for (i = 0; i < 4096; i = i + 1) begin
            rst = 1'b0; data = 0; step(1);
            rst = 1'b1;
            for (k = 0; k < 12; k = k + 1) begin data = i[k]; step(1); end
        end
        // ---- random, several densities, occasional asynchronous reset pulses
        for (j = 0; j < 10; j = j + 1) begin
            for (i = 0; i < 600; i = i + 1) begin
                seed = Tb_xs(seed); r = seed;
                case (j % 5)
                    0: data = r[0];
                    1: data = (r[3:0] < 12);
                    2: data = (r[3:0] < 4);
                    3: data = (r[3:0] < 14);
                    4: data = (r[2:0] != 0) ? data : ~data;
                endcase
                if (r[31:23] == 0) begin
                    rst = 1'b0;
                    if (r[20]) begin #1; rst = 1'b1; step(1); end          // pulse without a clock edge
                    else begin step(1 + r[21]); rst = 1'b1; end
                end else step(1);
            end
        end
        step(3);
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
