`timescale 1ns/1ps
// Testbench: decimal up/down counter, registered zero flag (async active-low reset).
// Long runs up and down (many wraps), alternating mode every cycle / every few cycles, mode changes exactly at
// the 0 and 9 boundaries, async resets (mid-cycle) at many phases, random stress.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        mode;
    wire [3:0] num_ref, num_dut;
    wire       zero_ref, zero_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_ref), .zero(zero_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_dut), .zero(zero_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({num_ref, zero_ref} !== {num_dut, zero_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b mode=%b exp num=%0d zero=%b got num=%0d zero=%b",
                                 $time, rst_n, mode, num_ref, zero_ref, num_dut, zero_dut);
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
        rst_n = 1'b0; mode = 1'b1;
        lfsr = 32'h0028_ABCD;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        cyc(35);                           // up, 3+ wraps
        mode = 1'b0; cyc(35);              // down
        mode = 1'b1; cyc(12);
        // reset then count down first (0 -> 9 wrap right after reset)
        rst_pulse(3, 14); mode = 1'b0; cyc(1); cyc(25);
        rst_pulse(6, 21); mode = 1'b1; cyc(1); cyc(25);
        // alternate every cycle
        for (i = 0; i < 60; i = i + 1) begin mode = i[0]; cyc(1); end
        for (i = 0; i < 60; i = i + 1) begin mode = ~i[0]; cyc(1); end
        // switch direction at the boundaries: run to 9 up, then go down; run to 0 down, then go up
        for (k = 0; k < 6; k = k + 1) begin
            mode = 1'b1; cyc(9 + k);
            mode = 1'b0; cyc(3 + k);
            mode = 1'b1; cyc(2);
            mode = 1'b0; cyc(10 + 2 * k);
            mode = 1'b1; cyc(1 + k);
        end
        // mode switching every 2/3 cycles
        for (i = 0; i < 100; i = i + 1) begin mode = (i % 5) < 2; cyc(1); end
        // async resets at all phases; various states
        for (k = 0; k < 20; k = k + 1) begin
            mode = k[1];
            cyc(1 + k);
            rst_pulse(1 + (k % 8), 12 + (k % 5));
            cyc(1);
            cyc(11);
        end
        // short resets that contain no clock edge
        for (k = 0; k < 8; k = k + 1) begin
            mode = k[0];
            cyc(3 + k);
            rst_pulse(1 + (k % 3), 3);
            cyc(14);
        end
        // reset released immediately before a clock edge
        for (k = 0; k < 4; k = k + 1) begin
            cyc(4 + k);
            rst_pulse(4, 5 + 1);   // releases at posedge+10-? just before next edge
            cyc(15);
        end
        // random stress
        for (i = 0; i < 6000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            mode = (lfsr[2:0] < 4) ? lfsr[3] : mode;
            if (lfsr[22:14] == 0) rst_pulse(1 + (lfsr[25:23] % 8), 1 + (lfsr[29:26] % 9) + (lfsr[30] ? 10 : 0));
            cyc(1);
        end
        cyc(30);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
