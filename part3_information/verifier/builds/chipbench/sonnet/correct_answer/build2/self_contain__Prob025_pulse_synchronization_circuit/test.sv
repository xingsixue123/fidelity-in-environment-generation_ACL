`timescale 1ns/1ps
// Testbench: toggle-based pulse synchroniser, clk_fast (period 10, rises at 5+10k) -> clk_slow (period 100,
// rises at 9+100k, i.e. 4 units after every 10th fast edge; the clocks never have simultaneous edges).
// Stimulus is applied 3 units after a clk_fast rising edge (never on an edge of either clock); outputs are
// sampled 2 units after every edge of both clocks.  data_in is a one-fast-cycle pulse, pulses are far apart.
// rst_n is asynchronous: it is asserted/released between edges, including a 0.5 ns pulse with no clock edge.
module tb;
    reg clk_fast = 1'b0;
    reg clk_slow = 1'b0;
    always #5 clk_fast = ~clk_fast;
    initial begin
        #9;
        forever begin clk_slow = 1'b1; #50; clk_slow = 1'b0; #50; end
    end

    reg rst_n, data_in;
    wire o_ref, o_dut;

    RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_ref));
    TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(o_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;

    task automatic check;
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (o_ref !== o_dut) begin
                    errors = errors + 1;
                    if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data_in=%b ref=%b dut=%b", $time, rst_n, data_in, o_ref, o_dut);
                end
            end
        end
    endtask
    always @(posedge clk_fast) begin #2; check; end
    always @(negedge clk_fast) begin #2; check; end
    always @(posedge clk_slow) begin #2; check; end
    always @(negedge clk_slow) begin #2; check; end

    integer fe = -1;                         // index of the latest clk_fast rising edge
    always @(posedge clk_fast) fe = fe + 1;

    reg [31:0] seed = 32'hA5A5F00D;
    function [31:0] Tb_xs(input [31:0] x);
        reg [31:0] y;
        begin y = x; y = y ^ (y << 13); y = y ^ (y >> 17); y = y ^ (y << 5); Tb_xs = y; end
    endfunction

    task automatic step(input integer n);
        repeat (n) begin @(posedge clk_fast); #3; end
    endtask
    // wait until the next fast edge (the one sampling data_in set now) has position p inside the slow period
    task automatic sync_pos(input integer p);
        begin while (((fe + 1) % 10) != p) step(1); end
    endtask
    task automatic pulse(input integer p);
        begin
            sync_pos(p);
            data_in = 1'b1; step(1); data_in = 1'b0;
        end
    endtask

    integer i, j, p, d, v;
    integer dl [0:20];
    reg [31:0] r;
    initial begin
        dl[0]=0; dl[1]=1; dl[2]=2; dl[3]=3; dl[4]=5; dl[5]=7; dl[6]=9; dl[7]=10; dl[8]=11; dl[9]=13; dl[10]=15;
        dl[11]=17; dl[12]=19; dl[13]=20; dl[14]=21; dl[15]=23; dl[16]=25; dl[17]=29; dl[18]=33; dl[19]=39; dl[20]=60;
        data_in = 1'b0;
        rst_n = 1'b1; #1 rst_n = 1'b0;
        @(posedge clk_fast); #3;
        step(4);                    // reset held across fast edges and a slow edge
        chk_en = 1'b1;
        rst_n = 1'b1;
        step(40);
        // ---- plain pulses at every position inside the slow period, twice (flag toggles 0->1 and 1->0)
        for (j = 0; j < 2; j = j + 1)
            for (p = 0; p < 10; p = p + 1) begin
                pulse(p); step(90 + p);
            end
        // pulses in descending order and a few more at the boundary positions
        for (p = 9; p >= 0; p = p - 1) begin pulse(p); step(75); end
        for (i = 0; i < 6; i = i + 1) begin pulse(0); step(100); pulse(1); step(100); pulse(9); step(100); end
        // ---- resets in the middle of the synchronisation (every pulse position x many delays)
        for (p = 0; p < 10; p = p + 1)
            for (i = 0; i < 21; i = i + 1) begin
                d = dl[i];
                v = (p * 21 + i) % 4;
                if ((p + i) % 2) begin pulse((p + 3) % 10); step(70); end   // flag already 1 before the main pulse
                pulse(p);
                step(d);
                case (v)
                    0: begin rst_n = 1'b0; step(2); rst_n = 1'b1; end
                    1: begin rst_n = 1'b0; #0.5; rst_n = 1'b1; end            // no clock edge inside
                    2: begin rst_n = 1'b0; data_in = 1'b1; step(1); data_in = 1'b0; step(1); rst_n = 1'b1; end
                    3: begin rst_n = 1'b0; step(1 + (i % 2) * 11); rst_n = 1'b1; end
                endcase
                step(45);
                if (i % 3 == 0) begin pulse((p + 7) % 10); step(60); end   // normal operation resumes after reset
            end
        // pulse right while data_in is high during reset release
        rst_n = 1'b0; data_in = 1'b1; step(2); rst_n = 1'b1; step(1); data_in = 1'b0; step(80);
        // ---- randomised pulses, gaps 60..260 fast cycles, occasional random resets
        for (j = 0; j < 150; j = j + 1) begin
            seed = Tb_xs(seed); r = seed;
            pulse(r[3:0] % 10);
            step(60 + (r[15:8] % 200));
            if (r[20:16] == 0) begin
                seed = Tb_xs(seed);
                rst_n = 1'b0;
                if (seed[0]) #0.5; else step(1 + seed[2:1]);
                rst_n = 1'b1;
                step(30);
            end
        end
        step(120);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin
        #40000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
