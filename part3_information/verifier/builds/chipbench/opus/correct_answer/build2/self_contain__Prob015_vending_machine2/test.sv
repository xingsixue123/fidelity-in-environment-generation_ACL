`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change right after a negedge (or at explicit off-edge times for async reset).
// Outputs are compared 1 ps before every clock edge (both edges): before a posedge the
// outputs reflect the amount and the sel value applied at the preceding negedge.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, d1, d2, sel;
    wire out1_ref, out2_ref, out3_ref;
    wire out1_dut, out2_dut, out3_dut;

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    int seed = 15015;
    int errors = 0, samples = 0, errortime = 0;
    int err_o1 = 0, errt_o1 = 0, err_o2 = 0, errt_o2 = 0, err_o3 = 0, errt_o3 = 0;

    task automatic check();
        samples++;
        if ({out1_ref, out2_ref, out3_ref} !== {out1_dut, out2_dut, out3_dut}) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (out1_ref !== out1_dut) begin if (err_o1 == 0) errt_o1 = $time; err_o1++; end
        if (out2_ref !== out2_dut) begin if (err_o2 == 0) errt_o2 = $time; err_o2++; end
        if (out3_ref !== out3_dut) begin if (err_o3 == 0) errt_o3 = $time; err_o3++; end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // one clock cycle of coin input (applied right after a negedge, held until the next negedge)
    task automatic coin(input logic c1, input logic c2, input logic s);
        d1 = c1; d2 = c2; sel = s;
        @(negedge clk);
    endtask

    // bring the amount back to 0: feed 0.5 yuan with sel=0 until out1 shows up, then let the purchase edge pass
    task automatic drain();
        sel = 1'b0; d2 = 1'b0; d1 = 1'b1;
        @(posedge clk); #1;
        while (out1_ref !== 1'b1) begin @(posedge clk); #1; end
        @(negedge clk); d1 = 1'b0;
        @(negedge clk);
    endtask

    task automatic rnd_cycles(input int n, input int p1, input int p2, input int psel);
        repeat (n) begin
            d1 = ($urandom_range(0, 99) < p1);
            d2 = ($urandom_range(0, 99) < p2);
            if ($urandom_range(0, 99) < psel) sel = ~sel;
            @(negedge clk);
        end
    endtask

    initial begin
        void'($urandom(seed));
        rst = 1'b1; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        #1 rst = 1'b0;                              // asynchronous reset from the start
        @(negedge clk); d1 = 1'b1; d2 = 1'b1;       // coins during reset are ignored
        @(negedge clk); @(negedge clk);
        rst = 1'b1; d1 = 1'b0; d2 = 1'b0;

        // ---- beverage 1 (1.5 yuan = 3 units) ----
        coin(1,0,0); coin(1,0,0); coin(1,0,0);      // 3 x 0.5 -> out1, no change
        coin(1,0,0);                                // purchase cycle: coin not counted
        coin(0,0,0); coin(0,0,0);
        coin(0,1,0); coin(0,1,0);                   // 2 x 1 = 2.0 -> out1 + out3
        coin(0,1,0);                                // purchase cycle: coin not counted
        coin(0,0,0);
        coin(1,0,0); coin(0,1,0);                   // 1.5 -> out1
        coin(0,0,0);
        coin(0,1,0); coin(1,0,0);                   // 1.5 -> out1
        coin(0,0,0);
        coin(1,1,0); coin(1,1,0); coin(1,1,0);      // both high: only d1 counts -> 1.5
        coin(1,1,0); coin(0,0,0);
        coin(1,0,0); coin(1,0,0); coin(0,1,0);      // 2.0 -> out1 + out3
        coin(0,0,0); coin(0,0,0);

        // ---- beverage 2 (2.5 yuan = 5 units) ----
        drain();
        sel = 1'b1;
        coin(0,1,1); coin(0,1,1); coin(1,0,1);      // 2.5 -> out2
        coin(0,0,1);
        coin(0,1,1); coin(0,1,1); coin(0,1,1);      // 3.0 -> out2 + out3
        coin(1,1,1);                                // purchase cycle: coin not counted
        coin(0,0,1);
        repeat (5) coin(1,0,1);                     // 5 x 0.5 -> out2
        coin(0,0,1);
        coin(1,1,1); coin(1,1,1); coin(0,1,1); coin(1,0,1); // 0.5+0.5+1+0.5 = 2.5 -> out2
        coin(0,0,1);
        coin(1,0,1); coin(0,1,1); coin(0,1,1);      // 2.5 -> out2
        coin(0,0,1); coin(0,0,1);

        // ---- sel changes while money is held ----
        drain();
        coin(0,1,1); coin(0,1,1);                   // 2.0 held for beverage 2
        coin(0,0,1); coin(0,0,1);
        coin(0,0,0);                                // switch to beverage 1 -> out1 + out3
        coin(0,0,0);
        coin(0,1,1); coin(0,1,1); coin(0,1,1);      // 3.0 -> out2 + out3 (first half-cycle) ...
        coin(0,0,0);                                // ... then sel=0: out1 + out3 (excess 1.5, one coin)
        coin(0,0,1);
        coin(1,0,1); coin(1,0,1); coin(1,0,1);      // 1.5 with sel=1: nothing
        coin(0,0,1);
        coin(0,0,0);                                // sel=0 -> out1
        coin(0,0,1);
        coin(0,1,0); coin(1,0,0); coin(0,0,0);      // 1.5 with sel=0 -> out1 visible in first half
        coin(0,0,1);                                // switch to sel=1 before the edge: no purchase
        coin(0,1,1); coin(0,0,1);                   // 2.5 -> out2
        coin(0,0,1); coin(0,0,0);

        // ---- random traffic ----
        rnd_cycles(300, 30, 30, 15);
        rnd_cycles(200, 60, 60, 40);
        rnd_cycles(200, 15, 15, 5);
        rnd_cycles(150, 50, 20, 50);

        // ---- asynchronous reset while a beverage output is active ----
        drain();
        coin(0,1,0);
        d1 = 1'b1; d2 = 1'b0;                        // amount reaches 1.5 at the next posedge -> out1
        @(posedge clk); #2 rst = 1'b0;              // out1 must drop at once
        @(negedge clk); @(negedge clk);
        rst = 1'b1;
        coin(0,0,0); coin(1,0,0); coin(0,0,0);       // amount restarted from 0
        coin(1,0,0); coin(0,0,0); coin(1,0,0); coin(0,0,0); coin(0,0,0);

        // ---- asynchronous reset with money held (amount must be cleared) ----
        drain();
        coin(0,1,1); coin(0,1,1);                    // 2.0 held for beverage 2
        coin(0,0,1);
        @(posedge clk); #2 rst = 1'b0;
        @(negedge clk); @(negedge clk);
        rst = 1'b1;
        coin(1,0,1); coin(0,0,1); coin(0,0,1);       // 0.5 only: no output
        coin(0,1,1); coin(0,1,1); coin(0,0,1); coin(0,0,1);  // 2.5 -> out2

        // ---- short reset pulse that covers no clock edge ----
        drain();
        coin(0,1,1); coin(0,1,1);                    // 2.0 held
        coin(0,0,1);
        @(posedge clk); #1 rst = 1'b0; #2 rst = 1'b1;
        @(negedge clk);
        coin(1,0,1); coin(0,0,1); coin(0,0,0); coin(0,0,0);  // 0.5 only: no output for either
        coin(0,1,0); coin(0,0,0); coin(0,0,0);       // 1.5 -> out1

        // ---- short reset pulse while out2 + out3 are active ----
        drain();
        coin(0,1,1); coin(0,1,1);
        d1 = 1'b0; d2 = 1'b1; sel = 1'b1;            // amount reaches 3.0 at the next posedge -> out2 + out3
        @(posedge clk); #1 rst = 1'b0; #2 rst = 1'b1;
        @(negedge clk);
        coin(0,0,1); coin(0,0,0); coin(0,0,0);

        rnd_cycles(200, 35, 35, 20);
        // reset in the middle of random traffic, released at a negedge
        @(posedge clk); #3 rst = 1'b0;
        rnd_cycles(2, 50, 50, 50);
        rst = 1'b1;
        rnd_cycles(150, 35, 35, 20);
        #1 $finish;
    end

    final begin
        if (err_o1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", err_o1, errt_o1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (err_o2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", err_o2, errt_o2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (err_o3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", err_o3, errt_o3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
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
