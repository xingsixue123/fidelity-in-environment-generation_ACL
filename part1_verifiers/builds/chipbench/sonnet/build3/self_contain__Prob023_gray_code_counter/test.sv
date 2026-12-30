`timescale 1ns/1ps
// Testbench: 4-bit Gray code counter (steps every 2nd clock, async active-low reset).
// Checks gray_out every 1 ns (sampled at x.5 ns). Async resets are applied at many different
// clock phases / pulse widths / run lengths so that both phase-reset and async-reset behaviour are checked.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5, 15, 25, ...

    reg        rst_n;
    wire [3:0] gray_ref, gray_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .gray_out(gray_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .gray_out(gray_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (gray_ref !== gray_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b exp=%b got=%b", $time, rst_n, gray_ref, gray_dut);
                end
            end
        end
    end

    // wait for n posedges, then +2 ns
    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    // async reset pulse: assert off ns after a posedge, hold w ns, release (off+w must not be a multiple of 10)
    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;   // never release exactly on a clock edge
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
        lfsr  = 32'hACE1_2468;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;                    // release at posedge+2
        cyc(80);                          // > 2 full gray cycles (32 clocks each)
        // async resets at all phases of the 2-clock step, asserted mid-cycle
        for (k = 0; k < 14; k = k + 1) begin
            cyc(3 + k);                   // alternate odd/even number of edges since last reset
            rst_pulse(1 + (k % 8), 12);   // spans at least one posedge
            cyc(1);
            cyc(10 + k * 3);
        end
        // short async pulses that do not contain a clock edge
        for (k = 0; k < 8; k = k + 1) begin
            cyc(5 + k);
            rst_pulse(1 + (k % 3), 3);
            cyc(2 + k);
        end
        // reset held for several cycles then released at different offsets
        for (k = 0; k < 6; k = k + 1) begin
            cyc(4 + k);
            rst_pulse(2 + (k % 6), 30 + k * 10 + 1);
            cyc(1 + k);
            cyc(37 + 2 * k);
        end
        // reset released just before / after a clock edge
        for (k = 0; k < 4; k = k + 1) begin
            cyc(7 + k);
            rst_pulse(4, 5 + 10 * k + 1);  // release at posedge + (10 + ..) + 0.. -> posedge+? (1ns before next edge)
            cyc(1);
            cyc(40);
        end
        // random reset pulses
        for (i = 0; i < 300; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            cyc(1 + (lfsr[7:0] % 40));
            if (lfsr[12:8] < 6) begin
                rst_pulse(1 + (lfsr[15:13] % 8), 1 + (lfsr[19:16] % 8) + ((lfsr[20] ? 10 : 0)));
            end
        end
        cyc(100);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
