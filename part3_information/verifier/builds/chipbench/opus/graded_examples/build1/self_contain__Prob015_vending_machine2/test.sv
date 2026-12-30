`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst,
    output logic d1,
    output logic d2,
    output logic sel
);
    int k;

    // one clock cycle with the given inputs (applied at a posedge)
    task automatic cyc(input logic a, input logic b, input logic s);
        @(posedge clk); d1 <= a; d2 <= b; sel <= s;
    endtask

    initial begin
        rst <= 1'b0; d1 <= 1'b0; d2 <= 1'b0; sel <= 1'b0;
        cyc(1, 1, 0);                    // coins during reset are ignored
        @(posedge clk); rst <= 1'b1; d1 <= 1'b0; d2 <= 1'b0;

        // --- beverage 1 (sel=0) ---
        cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);   // 3 x 0.5 -> vend, no change
        cyc(0,1,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);               // 1 + 0.5 -> vend
        cyc(1,0,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);               // 0.5 + 1 -> vend
        cyc(0,1,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);               // 1 + 1 = 2.0 -> vend + change
        cyc(0,1,0); cyc(0,0,0); cyc(0,1,0); cyc(1,1,0); cyc(0,0,0);   // gaps; vend cycle with coins (not counted)
        cyc(1,1,0); cyc(1,1,0); cyc(1,1,0); cyc(0,0,0); cyc(0,0,0);   // both high: only d1 counts
        cyc(0,1,0); cyc(0,1,0); cyc(0,1,0); cyc(0,1,0); cyc(0,0,0);   // vend cycles with coins present
        // --- beverage 2 (sel=1) ---
        cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,1); // 5 x 0.5 -> vend
        cyc(0,1,1); cyc(0,1,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,1);   // 2.5 exact
        cyc(0,1,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,1);   // 3.0 -> vend + change
        cyc(1,0,1); cyc(0,1,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,1);   // 0.5+1+1 = 2.5, coin in vend cycle
        cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(0,0,1); // both high
        cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,1); cyc(0,0,1);   // hold at 2.0 with sel=1
        cyc(0,0,0); cyc(0,0,0);                                        // switch sel -> bev1 + change
        cyc(0,1,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,0); cyc(0,0,1);   // 1.5 held, sel 1->0 vend
        cyc(0,1,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,0); cyc(0,0,0);   // 3.0 then sel=0: bev1 + one coin
        cyc(0,1,0); cyc(0,0,1); cyc(0,0,0); cyc(0,0,0);               // 1.0, sel toggles
        cyc(1,0,1); cyc(1,0,1); cyc(1,0,0); cyc(0,0,1); cyc(0,0,1); cyc(0,0,0);

        // --- asynchronous reset while amount is non-zero / while vending ---
        cyc(0,1,1); cyc(0,1,1); cyc(0,0,1);         // 2.0 accumulated, sel=1
        @(posedge clk); sel <= 1'b0;                // vending bev1 + change this cycle
        #2 rst <= 1'b0;                             // async reset mid-cycle
        @(negedge clk); #3 rst <= 1'b1;             // released mid-cycle
        cyc(0,0,0); cyc(0,0,0);
        cyc(0,1,1); cyc(1,0,1); cyc(0,0,1);         // 1.5, sel=1
        @(negedge clk); #2 rst <= 1'b0;             // reset held across a posedge with coins
        @(posedge clk); d2 <= 1'b1;
        @(posedge clk); rst <= 1'b1; d2 <= 1'b0;
        cyc(0,0,0); cyc(0,0,0);
        cyc(0,1,1); cyc(0,1,1);                     // reset pulse covering no edge
        @(posedge clk); d2 <= 1'b0;
        #1 rst <= 1'b0;
        #2 rst <= 1'b1;
        cyc(0,0,1); cyc(0,0,1); cyc(0,0,0);
        cyc(0,1,1); cyc(0,1,1);                     // synchronous-style reset at posedge
        @(posedge clk); rst <= 1'b0; d1 <= 1'b0; d2 <= 1'b0;
        @(posedge clk); rst <= 1'b1;
        cyc(0,0,1); cyc(0,0,0);

        // --- long random section: sticky sel, frequent coins, rare resets ---
        repeat (2000) begin
            @(posedge clk);
            k = $urandom % 100;
            d1 <= (k < 30) || (k >= 90);
            d2 <= (k >= 30 && k < 65) || (k >= 90);
            if (($urandom % 8) == 0) sel <= ~sel;
            if (($urandom % 80) == 0) begin
                #($urandom_range(1, 2)) rst <= 1'b0;
                k = $urandom_range(0, 3);
                if (k == 0) #1 rst <= 1'b1;
                else begin
                    repeat (k) @(clk);
                    #($urandom_range(1, 3)) rst <= 1'b1;
                end
            end
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_out1;
        int errortime_out1;
        int errors_out2;
        int errortime_out2;
        int errors_out3;
        int errortime_out3;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, d1, d2, sel;
    logic out1_ref, out2_ref, out3_ref;
    logic out1_dut, out2_dut, out3_dut;

    stimulus_gen stim1 (.clk, .rst, .d1, .d2, .sel);
    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { out1_ref, out2_ref, out3_ref } ===
                      ( { out1_ref, out2_ref, out3_ref } ^ { out1_dut, out2_dut, out3_dut } ^ { out1_ref, out2_ref, out3_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref)) begin
            if (stats1.errors_out1 == 0) stats1.errortime_out1 = $time;
            stats1.errors_out1++;
        end
        if (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref)) begin
            if (stats1.errors_out2 == 0) stats1.errortime_out2 = $time;
            stats1.errors_out2++;
        end
        if (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref)) begin
            if (stats1.errors_out3 == 0) stats1.errortime_out3 = $time;
            stats1.errors_out3++;
        end
        #1;
    end

    final begin
        if (stats1.errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", stats1.errors_out1, stats1.errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (stats1.errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", stats1.errors_out2, stats1.errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (stats1.errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", stats1.errors_out3, stats1.errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
