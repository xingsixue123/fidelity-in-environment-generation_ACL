// Testbench for the 5-state Moore FSM (async active-low reset rst, Moore output flag).
// Cycle layout (P = clk posedge, period 10): new inputs at P+3, compare at P+5 (right after a
// possible async reset), P+8 (inputs applied, state not yet clocked) and P'+2 (after next edge).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst, data;
    wire flag_ref, flag_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, j, s, n, dens;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (flag_ref !== flag_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d rst=%b data=%b flag ref=%b dut=%b", $time, tag, rst, data, flag_ref, flag_dut);
            end
        end
    endtask

    // one clock cycle; entered at P+3, returns at P'+3
    task automatic step(input d, input r);
        begin
            data = d; rst = r;
            #2 check(1);                    // P+5
            #3 check(2);                    // P+8
            @(posedge clk); #2 check(3);    // P'+2
            #1;
        end
    endtask

    // asynchronous reset pulse that lies entirely between two clock edges
    task automatic glitch(input d);
        begin
            data = d; rst = 0;
            #2 check(4);                    // P+5, reset still low -> flag must be 0
            rst = 1;
            #3 check(5);                    // P+8
            @(posedge clk); #2 check(3);
            #1;
        end
    endtask

    task automatic ones(input integer cnt);
        integer q;
        begin for (q = 0; q < cnt; q = q + 1) step(1, 1); end
    endtask

    initial begin
        rst = 1; data = 0;
        #1 rst = 0;                         // genuine falling edge on rst
        #1;                                 // t=2 (outputs are only compared from the first clock edge on)
        @(posedge clk); #2 check(3);        // t=7
        #1;                                 // t=8 = P+3
        // inputs toggling while reset is low: no effect
        step(1, 0); step(1, 0); step(0, 0); step(1, 0); step(1, 0);
        // release mid-cycle, directed walk over all states / transitions
        step(0, 1); step(0, 1);                         // S0 self loop
        ones(4);                                        // S0->S1->S2->S3->S4 (flag at the 4th)
        step(1, 1); ones(3); step(0, 1); step(0, 1);    // S4->S1 on 1 ; S1..S4 ; S4->S0 on 0 ; S0
        ones(2); step(0, 1); step(0, 1); step(1, 1); step(0, 1); step(1, 1); step(1, 1); step(0, 1); step(1, 1);
        ones(6); step(0, 1); ones(5); step(0, 1);
        // reset (held for 1, 2, 3 edges) from every state, then continue immediately
        for (s = 0; s <= 4; s = s + 1) begin
            for (n = 1; n <= 3; n = n + 1) begin
                step(0, 0);                             // clean start: S0
                for (j = 0; j < s; j = j + 1) step(1, 1);
                for (j = 0; j < n; j = j + 1) step($urandom, 0);
                ones(5); step(0, 1);
            end
        end
        // async glitch resets (no clock edge inside) from every state
        for (s = 0; s <= 4; s = s + 1) begin
            step(0, 0); step(0, 1);
            for (j = 0; j < s; j = j + 1) step(1, 1);
            glitch(1);
            ones(5); step(0, 1);
            for (j = 0; j < s; j = j + 1) step(1, 1);
            glitch(0);
            step(1, 1); ones(4); step(0, 1);
        end
        // random phase: several input densities, occasional resets and glitches
        for (dens = 0; dens < 5; dens = dens + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                case (dens)
                    0: step($urandom, 1);
                    1: step(($urandom % 8) != 0, 1);        // mostly ones
                    2: step(($urandom % 8) == 0, 1);        // mostly zeros
                    3: step(($urandom % 4) != 0, 1);
                    default: step($urandom, 1);
                endcase
                if (($urandom % 50) == 0) begin
                    n = 1 + ($urandom % 3);
                    for (j = 0; j < n; j = j + 1) step($urandom, 0);
                end
                if (($urandom % 50) == 0) glitch($urandom);
            end
        end
        step(0, 1); step(0, 1);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
