`timescale 1ns/1ps
// Testbench: simple stopwatch (no data inputs; only clk and async active-low rst_n).
// Runs the whole 60 min * 60 s sequence until the stopwatch pauses at minute 60 and keeps checking
// afterwards; asynchronous resets are applied (mid-cycle) at many points: start, second 59/60/1,
// minute rollover, 59->60 boundary, while paused, random points; each followed by a fresh run.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5, 15, ...

    reg rst_n;
    wire [5:0] sec_ref, min_ref, sec_dut, min_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(sec_ref), .minute(min_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(sec_dut), .minute(min_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({sec_ref, min_ref} !== {sec_dut, min_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b exp sec=%0d min=%0d  got sec=%0d min=%0d",
                                 $time, rst_n, sec_ref, min_ref, sec_dut, min_dut);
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

    // run n clocks after a release then reset (mid-cycle) and keep going
    task run_then_reset(input integer n, input integer off, input integer w);
        begin
            cyc(n);
            rst_pulse(off, w);
        end
    endtask

    integer i, k;
    reg [31:0] lfsr;
    initial begin
        rst_n = 1'b0;
        lfsr  = 32'hDEAD_BEEF;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        // 1) full run to pause + well past it
        cyc(60 * 60 + 400);
        // 2) reset while paused (assert mid-cycle), then full run again with different phase
        rst_pulse(3, 25);
        cyc(60 * 60 + 5);
        cyc(10);
        // 3) resets at boundaries of the second/minute counters
        run_then_reset(1,   2, 8);
        run_then_reset(58,  4, 8);
        run_then_reset(59,  6, 4);
        run_then_reset(60,  8, 4);
        run_then_reset(61,  1, 3);
        run_then_reset(62,  7, 12);
        run_then_reset(119, 2, 14);
        run_then_reset(120, 3, 14);
        run_then_reset(121, 5, 14);
        run_then_reset(179, 2, 4);
        run_then_reset(180, 2, 4);
        run_then_reset(60 * 59 + 1, 3, 4);
        run_then_reset(60 * 59 + 2, 3, 4);
        run_then_reset(60 * 60, 3, 4);        // second 60 of minute 59 (edge before pause)
        run_then_reset(60 * 60 + 1, 3, 4);    // paused
        run_then_reset(60 * 60 + 2, 6, 14);   // paused
        cyc(130);
        // 4) short resets that contain no clock edge, and long resets
        for (k = 0; k < 8; k = k + 1) begin
            run_then_reset(20 + 7 * k, 1 + k, 3);
            cyc(5 + k);
        end
        for (k = 0; k < 6; k = k + 1) begin
            run_then_reset(61 + k, 2 + k, 20 + 10 * k);
            cyc(3 + k);
        end
        // 5) random resets
        for (i = 0; i < 120; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            cyc(1 + (lfsr[9:0] % 300));
            rst_pulse(1 + (lfsr[12:10] % 8), 1 + (lfsr[16:13] % 9) + (lfsr[17] ? 10 : 0));
        end
        cyc(200);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #500000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
