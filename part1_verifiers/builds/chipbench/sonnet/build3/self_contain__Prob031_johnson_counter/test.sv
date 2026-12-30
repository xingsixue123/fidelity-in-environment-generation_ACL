`timescale 1ns/1ps
// Testbench: 4-bit Johnson counter with async active-low reset.
// Several full 8-state laps, async resets (mid-cycle, short pulses without clock edge, long) at every one of the
// 8 states, random reset stress.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    wire [3:0] q_ref, q_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .Q(q_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .Q(q_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (q_ref !== q_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b exp=%b got=%b", $time, rst_n, q_ref, q_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            @(posedge clk);
            #off;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
        end
    endtask

    integer i, k;
    reg [31:0] lfsr;
    initial begin
        rst_n = 1'b0;
        lfsr  = 32'h0031_1234;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        cyc(40);                               // 5 laps
        // reset in each of the 8 states, spanning a clock edge (async, mid-cycle), then run a bit
        for (k = 0; k < 16; k = k + 1) begin
            cyc(1 + k);
            rst_pulse(1 + (k % 8), 11 + (k % 4));
            cyc(1);
            cyc(5 + (k % 3));
        end
        // short reset pulses with no clock edge inside
        for (k = 0; k < 16; k = k + 1) begin
            cyc(1 + (k % 8));
            rst_pulse(1 + (k % 4), 2 + (k % 3));
            cyc(3);
        end
        // long resets
        for (k = 0; k < 4; k = k + 1) begin
            cyc(3 + k);
            rst_pulse(2 + k, 41 + 10 * k);
            cyc(2);
            cyc(10);
        end
        for (i = 0; i < 4000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            if (lfsr[23:16] < 12) rst_pulse(1 + (lfsr[26:24] % 8), 1 + (lfsr[30:27] % 9) + (lfsr[31] ? 10 : 0));
            cyc(1);
        end
        cyc(20);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
