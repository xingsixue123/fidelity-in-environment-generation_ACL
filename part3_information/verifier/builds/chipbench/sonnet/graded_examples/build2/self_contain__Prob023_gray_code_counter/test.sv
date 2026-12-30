`timescale 1ns/1ps
// Inputs (rst_n) change only at integer ns offsets 1..9 after a posedge (never on an edge).
// Outputs compared 4ns after posedge, 9ns after posedge, and 1ns after every rst_n change.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n;
    wire [3:0] q_ref, q_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .gray_out(q_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .gray_out(q_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (q_ref !== q_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d gray_out ref=%b dut=%b rst_n=%b", $time, tag, q_ref, q_dut, rst_n);
            end
        end
    endtask

    // regular sampling twice per clock period (first sample after the first posedge)
    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end
    // extra sampling right after every reset change (async behaviour between clock edges)
    always @(rst_n) begin
        if ($time > 5) begin #1 check(3); end
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    // reset pulse: assert 'a' ns after a posedge, keep it low 'h' ns, then release (never on an edge)
    task automatic rpulse(input integer a, input integer h);
        integer hh;
        begin
            hh = h;
            if (((a + hh) % 10) == 0) hh = hh + 1;
            @(posedge clk); #(a) rst_n = 0; #(hh) rst_n = 1;
        end
    endtask

    integer i, a, h, n;
    initial begin
        rst_n = 0;
        cyc(3); #1 rst_n = 1;                 // release shortly after a posedge
        cyc(140);                             // several complete 32-cycle Gray periods
        // directed asynchronous resets at every phase offset, state before reset varies
        for (a = 1; a <= 9; a = a + 1) begin
            cyc(2 + a);
            rpulse(a, 3);                     // short pulse, may or may not cover an edge
            cyc(10);
            rpulse(a, 14);                    // covers at least one edge
            cyc(11);
        end
        // reset held for several cycles with release at various phases
        for (a = 1; a <= 9; a = a + 1) begin
            cyc(5);
            rpulse(a, 22 + a);
            cyc(9);
        end
        // short pulses strictly inside a clock period (no edge inside): must still restart the sequence
        for (i = 0; i < 40; i = i + 1) begin
            cyc(1 + (i % 11));
            @(posedge clk); #(2 + (i % 4)) rst_n = 0; #(2) rst_n = 1;
        end
        cyc(25);
        // sweep: reset after every possible number of cycles since the previous reset (hits each counter phase, incl. wrap)
        for (i = 0; i < 75; i = i + 1) begin
            cyc(i);
            rpulse(1 + (i % 9), 3 + (i % 7) * 5);
        end
        cyc(70);
        // random resets
        for (i = 0; i < 300; i = i + 1) begin
            n = $urandom % 75;
            cyc(n);
            a = 1 + ($urandom % 9);
            h = 1 + ($urandom % 30);
            rpulse(a, h);
        end
        cyc(40);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
