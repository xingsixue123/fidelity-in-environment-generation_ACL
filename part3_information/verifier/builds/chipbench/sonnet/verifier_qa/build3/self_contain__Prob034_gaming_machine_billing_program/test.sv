`timescale 1ns/1ps

// Testbench: rising edges at 5,15,25.. ns; stimulus applied at +1 ns (resets also at other offsets);
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge; a reference bit that is X matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst_n, set, boost;
    reg  [9:0]  money;
    wire [9:0]  remain_ref, remain_dut;
    wire        yellow_ref, yellow_dut, red_ref, red_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                     .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

    integer errors = 0, samples = 0, err_remain = 0, err_yellow = 0, err_red = 0;
    integer seed = 32'h06a3e034;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(remain_ref, remain_dut, 10)) begin e = 1'b1; err_remain++; end
        if (bad_bits(yellow_ref, yellow_dut, 1))  begin e = 1'b1; err_yellow++; end
        if (bad_bits(red_ref,    red_dut,    1))  begin e = 1'b1; err_red++;    end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // before the first rising edge (t = 5 ns): reset was asserted asynchronously at t = 2 ns, so the outputs
    // must already show their reset values
    initial begin
        #3 check();
        #1 check();
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    task automatic charge(input [9:0] m);
        set = 1'b1; money = m; cyc(1); set = 1'b0;
    endtask

    // one random segment: set probability p_set/256, money class: 0 small, 1 medium, 2 full range, 3 near the top of the range
    task automatic rand_seg(input int n, input int p_set, input int mclass, input int p_boost, input int p_rst);
        integer k, r;
        for (k = 0; k < n; k++) begin
            r = $random(seed);
            set   = (r[7:0] < p_set);
            boost = (r[15:8] < p_boost);
            case (mclass)
                0: money = r[19:16] + r[23:20];                  // 0..30
                1: money = {2'b0, r[31:24]};                     // 0..255
                2: money = r[29:20];                             // full range
                default: money = 10'd1000 + r[24:20];            // 1000..1031 (wraps through 1023)
            endcase
            if (p_rst != 0 && r[30:16] < p_rst) begin
                #3 rst_n = 1'b0;
                if (r[3]) cyc(1); else #2;
                rst_n = 1'b1;
            end
            cyc(1);
        end
        set = 1'b0;
    endtask

    integer i, j;
    initial begin
        set = 1'b0; boost = 1'b0; money = 10'd0;
        rst_n = 1'b1;
        #2 rst_n = 1'b0;                 // asynchronous assertion before the first edge
        money = 10'd5; set = 1'b1;       // set during reset must be ignored
        cyc(3);
        set = 1'b0; money = 10'd0;
        rst_n = 1'b1;
        cyc(4);                          // empty machine: red high, yellow low, remain 0
        boost = 1'b1; cyc(3); boost = 1'b0; cyc(2);
        // ---- small charge, drain in normal mode through all warning levels
        charge(10'd12); cyc(16);
        charge(10'd9);  cyc(12);
        charge(10'd1);  cyc(4);
        charge(10'd10); cyc(13);
        charge(10'd11); cyc(14);
        charge(10'd2);  cyc(5);
        charge(10'd3);  cyc(6);
        // ---- boost mode drain (even and odd values, hold at 1)
        boost = 1'b1;
        charge(10'd12); cyc(8);
        charge(10'd13); cyc(9);
        charge(10'd1);  cyc(4);
        charge(10'd2);  cyc(4);
        charge(10'd3);  cyc(4);
        charge(10'd10); cyc(7);
        charge(10'd11); cyc(7);
        boost = 1'b0;
        // ---- boost toggled every cycle while draining
        charge(10'd30);
        for (i = 0; i < 40; i++) begin boost = ~boost; cyc(1); end
        boost = 1'b0;
        // ---- boost changes exactly at the cycle where remain crosses 1 -> 0 and 3 -> 1
        charge(10'd4); boost = 1'b1; cyc(1); boost = 1'b0; cyc(1); boost = 1'b1; cyc(1); boost = 1'b0; cyc(2);
        charge(10'd3); boost = 1'b1; cyc(1); boost = 1'b0; cyc(1); boost = 1'b1; cyc(3); boost = 1'b0; cyc(1);
        charge(10'd2); boost = 1'b0; cyc(1); boost = 1'b1; cyc(1); boost = 1'b0; cyc(3);
        charge(10'd1); boost = 1'b1; cyc(1); boost = 1'b0; cyc(1); boost = 1'b1; cyc(2); boost = 1'b0; cyc(2);
        // ---- consecutive charges (no deduction while set), set with money 0, set while boost
        set = 1'b1; money = 10'd5; cyc(3); money = 10'd0; cyc(2); money = 10'd7; boost = 1'b1; cyc(2); set = 1'b0; boost = 1'b0;
        cyc(30);
        // ---- overflow: wraps modulo 1024 (not saturating)
        charge(10'd1023); charge(10'd1023); cyc(6);
        charge(10'd512);  charge(10'd512); cyc(6);
        charge(10'd1000); cyc(2); charge(10'd100); cyc(2); charge(10'd1000); cyc(3);
        charge(10'd1023); cyc(3); boost = 1'b1; charge(10'd1023); cyc(3); boost = 1'b0;
        cyc(20);
        // ---- reset between edges, outputs must clear at once; red/yellow too
        #3 rst_n = 1'b0;
        cyc(2);
        #2 rst_n = 1'b1;
        cyc(3);
        charge(10'd6); cyc(3);
        #3 rst_n = 1'b0;                 // reset while yellow is on
        #2 rst_n = 1'b1;                 // pulse between edges
        cyc(4);
        charge(10'd20);
        #4 rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;                    // release right after an edge
        boost = 1'b1; cyc(4); boost = 1'b0;
        // reset while red is on (empty), and while boost red with remain 1
        #3 rst_n = 1'b0;
        cyc(1);
        #4 rst_n = 1'b1;
        cyc(3);
        charge(10'd1); boost = 1'b1; cyc(1);
        #3 rst_n = 1'b0;
        cyc(1);
        rst_n = 1'b1;
        cyc(3); boost = 1'b0;
        // ---- random segments
        rand_seg(1200, 12, 0, 40, 0);       // small charges, plenty of draining
        rand_seg(800,   3, 0, 128, 0);
        rand_seg(1200, 40, 1, 60, 0);
        rand_seg(1500, 25, 2, 100, 0);      // full-range money: lots of wrap-around
        rand_seg(1200, 30, 3, 100, 0);      // money near 1023
        rand_seg(1500, 10, 0, 90, 300);     // with random asynchronous resets
        rand_seg(1500, 30, 2, 128, 200);
        for (j = 0; j < 6; j++) begin
            rand_seg(600, 4 + j * 5, j % 3, 20 + j * 40, 0);
            charge(10'd0);
            rand_seg(100, 0, 0, 128, 0);    // drain
        end
        cyc(5);
        $finish;
    end

    final begin
        if (err_remain) $display("Hint: Output 'remain' has %0d mismatching samples.", err_remain);
        else            $display("Hint: Output 'remain' has no mismatches.");
        if (err_yellow) $display("Hint: Output 'yellow' has %0d mismatching samples.", err_yellow);
        else            $display("Hint: Output 'yellow' has no mismatches.");
        if (err_red)    $display("Hint: Output 'red' has %0d mismatching samples.", err_red);
        else            $display("Hint: Output 'red' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
