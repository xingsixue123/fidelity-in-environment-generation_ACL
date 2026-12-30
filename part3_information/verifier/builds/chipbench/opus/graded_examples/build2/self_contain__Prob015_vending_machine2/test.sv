`timescale 1 ps/1 ps

// Vending machine. Clock period 10 (posedges at 5,15,...). d1/d2/sel are level
// inputs changed right after posedges; out1..out3 (combinational in the
// accumulated amount and the current sel) are compared twice per cycle
// (3 time units after each clock edge).
// rst is active low and asynchronous ("0 at once, without waiting for a clock
// edge"): resets asserted mid-cycle are checked before the next edge and short
// rst pulses without a clock edge must clear the accumulated amount.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, d1, d2, sel;
    wire  out1_ref, out2_ref, out3_ref, out1_dut, out2_dut, out3_dut;

    int errors = 0, errortime = 0, samples = 0;
    int errors_o1 = 0, errortime_o1 = 0, errors_o2 = 0, errortime_o2 = 0, errors_o3 = 0, errortime_o3 = 0;

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    task automatic sample;
        samples++;
        if ({out1_ref, out2_ref, out3_ref} !== ({out1_ref, out2_ref, out3_ref} ^ {out1_dut, out2_dut, out3_dut} ^ {out1_ref, out2_ref, out3_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref)) begin if (errors_o1 == 0) errortime_o1 = $time; errors_o1++; end
        if (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref)) begin if (errors_o2 == 0) errortime_o2 = $time; errors_o2++; end
        if (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref)) begin if (errors_o3 == 0) errortime_o3 = $time; errors_o3++; end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();

    task automatic cyc(input logic c1, input logic c2, input logic s);
        @(posedge clk) begin d1 <= c1; d2 <= c2; sel <= s; end
    endtask

    task automatic reset_after_pos(input int cycles);
        @(posedge clk); #1 rst = 0;
        repeat (cycles) @(posedge clk);
        #1 rst = 1;
    endtask
    task automatic pulse_after_neg();
        @(negedge clk); #1 rst = 0; #1 rst = 1;
    endtask

    initial begin
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        repeat (3) @(posedge clk);
        #1 rst = 1;
        // beverage 1 exact: 0.5 x3
        cyc(1,0,0); cyc(1,0,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);
        // beverage 1 with 1+1 -> change
        cyc(0,1,0); cyc(0,1,0); cyc(0,0,0); cyc(0,0,0);
        // coins in the vending cycle are not counted
        cyc(0,1,0); cyc(1,0,0); cyc(1,1,0); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);
        // beverage 2 exact: 1+1+0.5
        cyc(0,1,1); cyc(0,1,1); cyc(1,0,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,1);
        // beverage 2 with change: 1+1+1
        cyc(0,1,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,1);
        // both coins high: only d1 counts
        cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(1,1,1); cyc(0,0,1);
        // switching sel while money is accumulated
        cyc(0,1,1); cyc(0,1,1); cyc(0,0,1); cyc(0,0,0); cyc(0,0,1);
        cyc(0,1,1); cyc(1,0,1); cyc(0,0,0); cyc(0,0,1);
        cyc(1,0,1); cyc(1,0,1); cyc(1,0,1); cyc(0,0,1); cyc(0,0,0); cyc(0,0,0);
        cyc(0,0,0); cyc(0,0,1); cyc(0,0,0);
        // idle with no coins
        repeat (5) cyc(0,0,$urandom);
        // reset with money inside / while vending
        cyc(0,1,1); cyc(0,1,1);
        reset_after_pos(2);
        cyc(1,0,1); cyc(0,1,1); cyc(0,1,1); cyc(0,0,1);
        cyc(0,1,0); cyc(1,0,0);
        reset_after_pos(1);
        cyc(0,0,0); cyc(1,0,0); cyc(0,0,0);
        // short asynchronous pulses must clear the amount
        cyc(0,1,1); cyc(0,1,1); pulse_after_neg(); cyc(1,0,1); cyc(0,0,1); cyc(0,0,1);
        cyc(0,1,0); pulse_after_neg(); cyc(1,0,0); cyc(0,0,0); cyc(0,0,0);
        // random
        for (int n = 0; n < 3000; n++) begin
            int r;
            r = $urandom_range(0, 199);
            if (r == 0) reset_after_pos($urandom_range(1, 2));
            else if (r == 1) pulse_after_neg();
            else begin
                logic s;
                s = sel;
                if ($urandom_range(0, 9) == 0) s = ~sel;
                case ($urandom_range(0, 5))
                    0, 1: cyc(0, 0, s);
                    2, 3: cyc(1, 0, s);
                    4:    cyc(0, 1, s);
                    5:    cyc(1, 1, s);
                endcase
            end
        end
        repeat (3) cyc(0,0,0);
        @(negedge clk);
        #4 $finish;
    end

    final begin
        if (errors_o1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errors_o1, errortime_o1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errors_o2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errors_o2, errortime_o2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errors_o3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errors_o3, errortime_o3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
