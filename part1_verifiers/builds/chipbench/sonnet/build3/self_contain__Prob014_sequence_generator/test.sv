`timescale 1ns/1ps
// Testbench: cyclic 001011 sequence generator with ASYNCHRONOUS active-low reset (stated in the prompt).
// Reset pulses are applied at arbitrary times, including short pulses that never span a clock edge
// (a synchronous-reset design would ignore those) and pulses that span several edges.
module tb;
    reg  clk = 0;
    always #5 clk = ~clk;       // posedge at 5, 15, ...

    reg  rst_n;
    wire data_ref, data_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if (data_ref !== data_dut) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b exp data=%b got %b", $time, rst_n, data_ref, data_dut);
                end
            end
        end
    end

    // asynchronous reset pulse: start a ns after the next posedge, last h ns
    task pulse(input integer a, input integer h);
        integer hh;
        begin
            hh = h;
            if (((a + hh) % 10) == 0) hh = hh + 1;     // never release exactly on a clock edge
            @(posedge clk);
            #(a);
            rst_n = 0;
            #(hh);
            rst_n = 1;
        end
    endtask

    integer i, a, h, w;
    reg [31:0] lf;
    initial begin
        rst_n = 1;
        #1;
        rst_n = 0;                       // initial reset, held over three edges
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        chk = 1;
        repeat (40) @(posedge clk);      // free run: > 6 full periods

        // directed async pulses at every offset within the clock period, 1..4 ns long
        for (a = 1; a <= 9; a = a + 1) begin
            if (a != 5) begin
                pulse(a, 1);
                repeat (14) @(posedge clk);
                pulse(a, 3);
                repeat (14) @(posedge clk);
            end
        end
        // long resets spanning several edges
        pulse(2, 37); repeat (20) @(posedge clk);
        pulse(7, 61); repeat (20) @(posedge clk);
        // reset right after the output bit 1 appeared / at each phase of the 6-cycle sequence
        for (i = 0; i < 12; i = i + 1) begin
            repeat (i) @(posedge clk);
            pulse(3, 2);
            repeat (13) @(posedge clk);
        end
        // random
        lf = 32'h1BADB002;
        for (i = 0; i < 400; i = i + 1) begin
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            w = lf[3:0];                 // 0..15 cycles of free run
            a = 1 + (lf[7:4] % 9);       // 1..9
            if (a == 5) a = 6;
            h = 1 + lf[12:8];            // 1..32 ns
            repeat (w) @(posedge clk);
            pulse(a, h);
        end
        repeat (30) @(posedge clk);
        #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
