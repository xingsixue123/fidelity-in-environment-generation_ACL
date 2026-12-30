`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// The reset type is not specified -> reset-type-agnostic: reset is asserted 2 ps after a
// negedge, held over >= 2 posedges, and comparison is suspended from the assertion until
// after the first posedge AND the first negedge inside reset (clkn is negedge-clocked).
// Reset is released 2 ps after an edge (never on an edge), sometimes in the low phase of
// clk_in (next edge is a posedge) and sometimes in the high phase (next edge is a negedge).
// The divided clock is compared 1 ps before and 1 ps after every clk_in edge, so any
// half-cycle phase error or duty-cycle error is detected.
module tb();
    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic chk_en = 1'b0;
    wire clk_out7_ref, clk_out7_dut;

    RefModule good1 (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
    TopModule top_module1 (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_o = 0, errt_o = 0;

    task automatic check();
        if (chk_en) begin
            samples++;
            if (clk_out7_ref !== clk_out7_dut) begin
                if (errors == 0) errortime = $time;
                errors++;
                if (err_o == 0) errt_o = $time;
                err_o++;
            end
        end
    endtask

    // samples at edge-1 and edge+1: 4,6, 9,11, 14,16, ...
    initial begin
        #4;
        forever begin check(); #2; check(); #3; end
    end

    // assert reset 2 ps after a negedge; resume checking once a posedge and a negedge
    // have occurred inside reset
    task automatic do_reset(input int hold_negedges);
        @(negedge clk_in); #2;
        rst = 1'b0; chk_en = 1'b0;
        @(posedge clk_in); @(negedge clk_in);
        chk_en = 1'b1;
        repeat (hold_negedges) @(negedge clk_in);
    endtask

    initial begin
        rst = 1'b1;
        #1 rst = 1'b0;
        @(posedge clk_in); @(negedge clk_in);
        chk_en = 1'b1;
        @(negedge clk_in); #2 rst = 1'b1;   // released in the low phase of clk_in
        repeat (7*12) @(negedge clk_in);    // 12 full output periods

        // mid-run resets at every counter phase, released at different points
        for (int k = 0; k < 7; k++) begin
            repeat (7*2 + k) @(negedge clk_in);
            do_reset(1 + k % 2);
            if (k % 2) begin
                #2 rst = 1'b1;                      // release in the low phase (after a negedge)
            end else begin
                @(posedge clk_in); #2 rst = 1'b1;   // release in the high phase (after a posedge)
            end
        end
        repeat (7*6 + 3) @(negedge clk_in);

        // long reset
        do_reset(9);
        @(posedge clk_in); #3 rst = 1'b1;
        repeat (7*4 + 5) @(negedge clk_in);
        do_reset(3);
        #3 rst = 1'b1;
        repeat (7*10) @(negedge clk_in);
        #2 $finish;
    end

    final begin
        if (err_o) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", err_o, errt_o);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
