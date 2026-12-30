`timescale 1 ps/1 ps
`default_nettype wire

module tb_stim (
    input        clk,
    output logic rst,
    output logic d1,
    output logic d2,
    output logic sel
);
    // inputs change 2 time units after the rising edge (posedges at 5, 15, ...)
    // d1/d2 are level signals: each rising edge that samples d1 (or d2) high adds a coin
    task automatic cyc(input logic c1, input logic c2, input logic s);
        @(posedge clk); #2;
        d1 = c1; d2 = c2; sel = s;
    endtask

    task automatic idle(input int n, input logic s);
        repeat (n) cyc(1'b0, 1'b0, s);
    endtask

    int i, k;
    logic s;
    initial begin
        rst = 1'b1; d1 = 1'b0; d2 = 1'b0; sel = 1'b0;
        #2 rst = 1'b0;                       // asynchronous reset before the first edge
        d1 = 1'b1;                           // coins while in reset are ignored
        repeat (2) @(posedge clk);
        #4 rst = 1'b1;                       // released mid-phase
        d1 = 1'b0;
        // beverage 1 with 0.5-yuan coins only (3 coins), with gaps
        cyc(1, 0, 0); idle(2, 0); cyc(1, 0, 0); cyc(1, 0, 0); idle(3, 0);
        // beverage 1 with exact 1 + 0.5, and 1 + 1 (change)
        cyc(0, 1, 0); cyc(1, 0, 0); idle(2, 0);
        cyc(0, 1, 0); cyc(0, 1, 0); idle(2, 0);
        cyc(1, 0, 0); cyc(0, 1, 0); cyc(0, 1, 0); idle(2, 0);   // 0.5 + 1 = 1.5 -> vend, 3rd coin not counted
        // beverage 2: exact 2.5, 3.0 (change), coins during the vend cycle ignored
        cyc(0, 1, 1); cyc(0, 1, 1); cyc(1, 0, 1); idle(2, 1);
        cyc(0, 1, 1); cyc(0, 1, 1); cyc(0, 1, 1); cyc(0, 1, 1); idle(2, 1);
        cyc(1, 0, 1); cyc(1, 0, 1); cyc(1, 0, 1); cyc(1, 0, 1); cyc(1, 0, 1); cyc(1, 0, 1); idle(2, 1);
        cyc(1, 0, 1); cyc(0, 1, 1); cyc(0, 1, 1); cyc(1, 1, 1); cyc(0, 0, 1); idle(2, 1);
        // both coins high: only d1 counts
        repeat (8) cyc(1, 1, 0);
        repeat (12) cyc(1, 1, 1);
        // continuous coins (one coin every cycle)
        repeat (16) cyc(0, 1, 0);
        repeat (16) cyc(0, 1, 1);
        repeat (16) cyc(1, 0, 0);
        repeat (16) cyc(1, 0, 1);
        // sel switched while money is pending (outputs follow the current sel)
        for (k = 0; k <= 6; k++) begin
            cyc(1'b0, 1'b0, 1'b1);
            for (i = 0; i < k; i++) cyc(1'b1, 1'b0, 1'b1);
            cyc(1'b0, 1'b0, 1'b1);
            cyc(1'b0, 1'b0, 1'b0);   // switch to beverage 1
            cyc(1'b0, 1'b0, 1'b1);
            cyc(1'b0, 1'b0, 1'b0);
            idle(2, 1'b1);
        end
        cyc(0, 1, 1); cyc(0, 1, 1); cyc(0, 0, 1); cyc(0, 0, 0); cyc(0, 0, 1); idle(3, 1);
        // asynchronous resets with money pending / in the vend cycle
        for (k = 0; k <= 6; k++) begin
            s = k[0];
            for (i = 0; i < k; i++) cyc(1'b1, 1'b0, s);
            @(posedge clk);
            #($urandom_range(3, 4)) rst = 1'b0;     // between edges: outputs/amount 0 at once
            d1 = $urandom; d2 = $urandom;
            #($urandom_range(1, 3)) rst = 1'b1;     // released before the next rising edge
            d1 = 1'b0; d2 = 1'b0;
            cyc(1'b0, 1'b1, s); cyc(1'b0, 1'b0, s); cyc(1'b0, 1'b1, s); cyc(1'b0, 1'b0, s);
            idle(3, s);
        end
        // reset held over several edges with coins inserted
        cyc(0, 1, 1); cyc(0, 1, 1);
        @(posedge clk); #6 rst = 1'b0;
        repeat (3) begin @(posedge clk); #2 d1 = $urandom; d2 = $urandom; sel = $urandom; end
        #3 rst = 1'b1;
        idle(2, 1);
        // random traffic
        repeat (2500) begin
            logic c1, c2;
            c1 = (($urandom % 100) < 30);
            c2 = (($urandom % 100) < 35);
            if (($urandom % 12) == 0) s = ~s;
            cyc(c1, c2, s);
            if (($urandom % 150) == 0) begin
                #($urandom_range(1, 4)) rst = 1'b0;
                #($urandom_range(1, 3)) rst = 1'b1;
            end
        end
        // random with fast sel toggling
        repeat (600) cyc($urandom, $urandom, $urandom);
        idle(4, 0);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_out1 = 0, errortime_out1 = 0;
    int errors_out2 = 0, errortime_out2 = 0;
    int errors_out3 = 0, errortime_out3 = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ...

    logic rst, d1, d2, sel;
    logic out1_ref, out1_dut, out2_ref, out2_dut, out3_ref, out3_dut;

    tb_stim stim1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel));

    RefModule good1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                     .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (out1_ref !== (out1_ref ^ out1_dut ^ out1_ref)) begin
                if (errors_out1 == 0) errortime_out1 = $time;
                errors_out1++; bad = 1'b1;
            end
            if (out2_ref !== (out2_ref ^ out2_dut ^ out2_ref)) begin
                if (errors_out2 == 0) errortime_out2 = $time;
                errors_out2++; bad = 1'b1;
            end
            if (out3_ref !== (out3_ref ^ out3_dut ^ out3_ref)) begin
                if (errors_out3 == 0) errortime_out3 = $time;
                errors_out3++; bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_out1) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out1", errors_out1, errortime_out1);
        else $display("Hint: Output '%s' has no mismatches.", "out1");
        if (errors_out2) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out2", errors_out2, errortime_out2);
        else $display("Hint: Output '%s' has no mismatches.", "out2");
        if (errors_out3) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "out3", errors_out3, errortime_out3);
        else $display("Hint: Output '%s' has no mismatches.", "out3");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #3000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
