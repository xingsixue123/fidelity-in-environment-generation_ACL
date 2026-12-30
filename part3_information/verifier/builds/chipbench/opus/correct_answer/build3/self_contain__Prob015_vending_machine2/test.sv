`timescale 1 ps/1 ps

// Vending machine: random coin levels (d1, d2, both, none) with sel changing at random (also while an
// amount is pending and in purchase cycles), sequences hitting exact price / price+0.5 / price+1 for both beverages,
// asynchronous resets between clock edges (outputs must be 0 at once).
module tb();
    logic rst;
    logic d1;
    logic d2;
    logic sel;
    wire out1_ref, out1_dut;
    wire out2_ref, out2_dut;
    wire out3_ref, out3_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_out1 = 1;
    bit en_out2 = 1;
    bit en_out3 = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_out1 && out1_ref !== 'x && out1_ref !== out1_dut) note(0, bad);
            if (en_out2 && out2_ref !== 'x && out2_ref !== out2_dut) note(1, bad);
            if (en_out3 && out3_ref !== 'x && out3_ref !== out3_dut) note(2, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic async_reset(input int cycles);
        #2 rst = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst = 1;
    endtask

    initial begin : stimulus
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst = 1;
        repeat (4000) begin
            case ($urandom_range(0, 9))
                0, 1, 2: begin d1 = 1; d2 = 0; end
                3, 4, 5: begin d1 = 0; d2 = 1; end
                6: begin d1 = 1; d2 = 1; end
                default: begin d1 = 0; d2 = 0; end
            endcase
            if ($urandom_range(0, 5) == 0) sel = ~sel;
            if ($urandom_range(0, 150) == 0) async_reset($urandom_range(0, 2));
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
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
