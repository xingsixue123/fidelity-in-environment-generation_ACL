// Testbench for self_contain__Prob015_vending_machine2
module tb;
    // clock: period 100, posedge at 50+100k
    reg clk = 0;
    always #50 clk = ~clk;

    reg  rst;
    reg  d1;
    reg  d2;
    reg  sel;
    wire out1_ref, out1_dut;
    wire out2_ref, out2_dut;
    wire out3_ref, out3_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

    integer errors  = 0;
    integer samples = 0;

    // bit i is compared when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
    function automatic bit differs(input integer n, input [255:0] r, input [255:0] d, input [255:0] c);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < n; i = i + 1)
                if (c[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        reg bad;
        begin
            samples = samples + 1;
            bad = 0;
            if (differs(1, out1_ref, out1_dut, {256{1'b1}})) bad = 1;
            if (differs(1, out2_ref, out2_dut, {256{1'b1}})) bad = 1;
            if (differs(1, out3_ref, out3_dut, {256{1'b1}})) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t in: rst=%h d1=%h d2=%h sel=%h | out1 ref=%h dut=%h out2 ref=%h dut=%h out3 ref=%h dut=%h", $time, rst, d1, d2, sel, out1_ref, out1_dut, out2_ref, out2_dut, out3_ref, out3_dut);
                end
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): 20 after posedge, 20 after negedge, 10 before posedge.
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // advance to the next clock edge + 10: synchronous inputs change here
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // asynchronous reset pulse: call right after tick (posedge+10); asserts at posedge+40, releases `hold` later
    task automatic arst(input integer hold);
        begin
            #30; rst = 0;
            #hold; rst = 1;
        end
    endtask
    function automatic integer pick_hold(input integer r);
        // release lands at posedge+60, +80, +95, +95 (next cycle), +35 (next cycle), +95 (two cycles later)
        case (r % 6)
            0: pick_hold = 20;
            1: pick_hold = 40;
            2: pick_hold = 55;
            3: pick_hold = 155;
            4: pick_hold = 195;
            default: pick_hold = 255;
        endcase
    endfunction

    integer k, p1, p2, psel;


    initial begin
        rst = 1; d1 = 0; d2 = 0; sel = 0;
        #5 rst = 0;
        #185 rst = 1;
        repeat (2) tick;
        // directed purchases
        // beverage 1 with three 0.5 coins
        tick; sel = 0; d1 = 1;  tick; tick; tick; d1 = 0; repeat (3) tick;
        // beverage 1 with 1 + 1 (excess: change)
        tick; sel = 0; d2 = 1;  tick; tick; d2 = 0; repeat (3) tick;
        // beverage 2 with 0.5 coins only
        tick; sel = 1; d1 = 1; repeat (6) tick; d1 = 0; repeat (3) tick;
        // beverage 2 with 1+1+1 (excess 0.5)
        tick; sel = 1; d2 = 1; repeat (4) tick; d2 = 0; repeat (3) tick;
        // beverage 2 with 1+1 then 0.5 x1 then 1 -> exactly 2.5 / excess
        tick; sel = 1; d2 = 1; tick; tick; d2 = 0; d1 = 1; tick; d1 = 0; d2 = 1; tick; d2 = 0; repeat (3) tick;
        // d1 and d2 together: only d1 counts
        tick; sel = 0; d1 = 1; d2 = 1; repeat (4) tick; d1 = 0; d2 = 0; repeat (3) tick;
        tick; sel = 1; d1 = 1; d2 = 1; repeat (7) tick; d1 = 0; d2 = 0; repeat (3) tick;
        // coins during the dispensing cycle are not counted: keep d2 high for a long time
        tick; sel = 0; d2 = 1; repeat (20) tick; d2 = 0; repeat (2) tick;
        // sel switching while the amount is accumulated
        tick; sel = 1; d2 = 1; tick; sel = 0; d2 = 0; repeat (3) tick;
        tick; sel = 1; d2 = 1; tick; d2 = 0; d1 = 1; tick; d1 = 0; sel = 0; tick; sel = 1; tick; sel = 0; repeat (3) tick;
        tick; sel = 1; d1 = 1; tick; tick; tick; tick; d1 = 0; sel = 0; repeat (3) tick;
        // reset while an output is active / while an amount is stored
        for (k = 0; k < 12; k = k + 1) begin
            tick; sel = k[0]; d1 = 0; d2 = 1;
            tick; tick;
            if (k[0]) tick;
            arst(pick_hold(k));
            tick; d2 = 0; d1 = 1; tick; tick; tick; d1 = 0; repeat (2) tick;
        end
        // random traffic, different coin / selection densities, random asynchronous resets
        for (k = 0; k < 6000; k = k + 1) begin
            tick;
            if (k % 500 == 0) begin
                p1 = $urandom_range(5, 60); p2 = $urandom_range(5, 60); psel = $urandom_range(2, 70);
            end
            d1 = ($urandom_range(0, 99) < p1);
            d2 = ($urandom_range(0, 99) < p2);
            if ($urandom_range(0, 99) < psel) sel = $urandom;
            if ($urandom_range(0, 99) < 2) arst(pick_hold($urandom));
        end
        repeat (4) tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
