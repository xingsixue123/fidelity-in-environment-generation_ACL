`timescale 1 ps/1 ps

// 8.7x fractional divider: several full 87-cycle super-periods after reset, cycle-exact waveform
// (as fixed by the clarification), plus resets in the middle of a super-period. rst is active low but not specified
// as synchronous or asynchronous: outputs are not compared from its assertion until one rising edge in reset has
// passed.
module tb();
    logic rst;
    wire clk_out_ref, clk_out_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk_in(clk), .rst(rst), .clk_out(clk_out_ref));
    TopModule top_module1 (.clk_in(clk), .rst(rst), .clk_out(clk_out_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_clk_out = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_clk_out && clk_out_ref !== 'x && clk_out_ref !== clk_out_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic lenient_reset(input int cycles);
        rst = 0; chk_en = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat (cycles) @(negedge clk);
        #3 rst = 1;
    endtask

    initial begin : stimulus
        rst = 0;
        lenient_reset(1);
        repeat (600) @(negedge clk);
        for (int i = 0; i < 6; i++) begin
            repeat ($urandom_range(5, 130)) @(negedge clk);
            lenient_reset($urandom_range(1, 3));
        end
        repeat (400) @(negedge clk);
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");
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
