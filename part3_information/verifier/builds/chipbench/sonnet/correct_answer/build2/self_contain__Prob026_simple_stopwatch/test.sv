`timescale 1ns/1ps
// Testbench: simple stopwatch (second 1..60, minute 0..60 then pause), asynchronous active-low reset.
// Timeline per cycle (rel. to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [5:0] s_ref, m_ref, s_dut, m_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(s_ref), .minute(m_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(s_dut), .minute(m_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if ({s_ref, m_ref} !== {s_dut, m_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b ref=%0d:%0d dut=%0d:%0d", $time, rst_n, m_ref, s_ref, m_dut, s_dut);
                end
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    reg [31:0] seed = 32'h26262626;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk); #3; end
    endtask
    // reset kinds: 0 = held for one edge, 1 = held for three edges, 2 = short pulse without a clock edge
    task automatic do_reset(input integer kind);
        begin
            rst_n = 1'b0;
            case (kind)
                0: step(1);
                1: step(3);
                default: begin #1; end
            endcase
            rst_n = 1'b1;
        end
    endtask

    integer i, k;
    integer marks [0:23];
    reg [31:0] r;
    initial begin
        marks[0]=1; marks[1]=2; marks[2]=30; marks[3]=58; marks[4]=59; marks[5]=60; marks[6]=61; marks[7]=62; marks[8]=63;
        marks[9]=119; marks[10]=120; marks[11]=121; marks[12]=122; marks[13]=600; marks[14]=1799; marks[15]=1800; marks[16]=1801;
        marks[17]=3539; marks[18]=3540; marks[19]=3541; marks[20]=3598; marks[21]=3599; marks[22]=3600; marks[23]=3601;
        rst_n = 1'b1; #1 rst_n = 1'b0;
        @(posedge clk); #3;
        chk_en = 1'b1;
        step(2);
        rst_n = 1'b1;
        step(3601 + 200);                    // up to minute=60 pause and well beyond
        // reset while paused (async, mid cycle), then count again across two minute boundaries
        do_reset(0);
        step(130);
        // reset after N cycles for N around the boundaries, all three reset kinds
        for (i = 0; i < 24; i = i + 1) begin
            for (k = 0; k < 3; k = k + 1) begin
                do_reset(k);
                step(marks[i] + (k == 2 ? 1 : 0));
                do_reset((k + i) % 3);
                step(5 + (i % 4));
            end
        end
        // second complete run, with a restart in the middle of a minute and one at the very last tick
        do_reset(1);
        step(1000);
        do_reset(2);
        step(3601 + 10);
        do_reset(0);
        step(3600);                          // stops one cycle short of the pause, continue below
        step(20);
        // randomised resets with different run lengths
        for (i = 0; i < 80; i = i + 1) begin
            seed = Tb_xs(seed); r = seed;
            step(1 + (r[11:0] % 400));
            do_reset(r[13:12] % 3);
            step(1 + (r[19:16]));
        end
        // final: long uninterrupted run into the pause again
        do_reset(0);
        step(3601 + 100);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
