`timescale 1 ps/1 ps

// Divide-by-7 (50% duty) clock: clk_out7 is sampled 1 ps before every rising and falling edge of clk_in
// (exact waveform and phase relative to reset release, as fixed by the clarification). Several resets of different
// lengths, released at different points of the clk_in cycle. rst is active low but not specified as synchronous or
// asynchronous: outputs are not compared from its assertion until a rising and a falling edge in reset have passed.
module tb();
    logic rst;
    wire clk_out7_ref, clk_out7_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk_in(clk), .rst(rst), .clk_out7(clk_out7_ref));
    TopModule top_module1 (.clk_in(clk), .rst(rst), .clk_out7(clk_out7_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_clk_out7 = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_clk_out7 && clk_out7_ref !== 'x && clk_out7_ref !== clk_out7_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic lenient_reset(input int cycles, input int rel);
        rst = 0; chk_en = 0;
        @(posedge clk); @(negedge clk); #1 chk_en = 1;
        repeat (cycles) @(negedge clk);
        #(rel) rst = 1;
    endtask

    initial begin : stimulus
        rst = 0;
        lenient_reset(1, 2);
        repeat (100) @(negedge clk);
        for (int i = 0; i < 12; i++) begin
            #($urandom_range(1, 3)) ;
            lenient_reset($urandom_range(0, 2), $urandom_range(0, 1) ? 2 : 7);
            repeat ($urandom_range(20, 60)) @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
