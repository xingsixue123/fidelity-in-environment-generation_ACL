`timescale 1ns/1ps
// Testbench for the asynchronous FIFO (WIDTH=8, DEPTH=16, default parameters).
// Two unrelated clocks: wclk edges always fall on integer ns, rclk edges on half-integer ns, so the clocks never have
// coincident edges. Their periods change between phases (wclk/rclk: 10/14, 18/8, 12/12, 10/8, 8/18 ns).
// Write-side inputs change 3 ns after a wclk edge, read-side inputs 3 ns after an rclk edge, resets at quarter-ns offsets.
// All outputs are compared 2 ns after every wclk and rclk rising edge (and right after each asynchronous reset event).
// wfull / rempty are checked exactly (pointer latency: 1 own edge + 2 edges of the other clock, flags change right after
// the edge that moves the local pointer). rdata is compared only after a read has been accepted since the last reset.

// RAM provided by the task (the candidate must not define it)
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end 

always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end 

endmodule  

module tb;
    real w_half = 5.0;
    real r_half = 7.0;
    reg  wclk = 1'b0;
    reg  rclk = 1'b0;
    initial forever #(w_half) wclk = ~wclk;
    initial begin
        #0.5;
        forever #(r_half) rclk = ~rclk;
    end

    reg        wrstn = 1'b1;
    reg        rrstn = 1'b1;
    reg        winc  = 1'b0;
    reg        rinc  = 1'b0;
    reg  [7:0] wdata = 8'd0;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    integer errors   = 0;
    integer samples  = 0;
    reg     chk_en   = 1'b0;
    reg     rd_valid = 1'b0;

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) rd_valid <= 1'b0;
        else if (rinc && !rempty_r) rd_valid <= 1'b1;
    end

    task automatic check;
        reg bad;
        begin
            if (chk_en) begin
                samples = samples + 1;
                bad = 1'b0;
                if ({wfull_r, rempty_r} !== {wfull_d, rempty_d}) bad = 1'b1;
                if (rd_valid && (rdata_r !== rdata_d)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t full ref=%b dut=%b empty ref=%b dut=%b rdata ref=%h dut=%h valid=%b",
                                 $time, wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, rd_valid);
                end
            end
        end
    endtask

    always @(posedge wclk) begin #2; check; end
    always @(posedge rclk) begin #2; check; end

    // ---------------- deterministic PRNG ----------------
    reg [31:0] seed = 32'h1D872B41;
    function [31:0] rnd;
        input integer dummy;
        begin
            seed = seed ^ (seed << 13);
            seed = seed ^ (seed >> 17);
            seed = seed ^ (seed << 5);
            rnd  = seed;
        end
    endfunction

    // ---------------- per-domain stimulus processes ----------------
    integer w_p = 0;       // percent probability of winc per wclk cycle
    integer r_p = 0;       // percent probability of rinc per rclk cycle
    always @(posedge wclk) begin
        #3;
        winc  = ((rnd(0) % 100) < w_p);
        wdata = rnd(0);
    end
    always @(posedge rclk) begin
        #3;
        rinc = ((rnd(0) % 100) < r_p);
    end

    // ---------------- controller helpers ----------------
    task automatic wait_w(input integer n);
        begin repeat (n) @(posedge wclk); end
    endtask
    task automatic wait_r(input integer n);
        begin repeat (n) @(posedge rclk); end
    endtask
    task automatic rates(input integer pw, input integer pr);
        begin
            @(posedge wclk); #3.25;
            w_p = pw; r_p = pr;
        end
    endtask
    task automatic wpulse;           // exactly one write attempt
        begin
            @(posedge wclk); #3.25; w_p = 100;
            @(posedge wclk); #3.25; w_p = 0;
        end
    endtask
    task automatic rpulse;           // exactly one read attempt
        begin
            @(posedge rclk); #3.25; r_p = 100;
            @(posedge rclk); #3.25; r_p = 0;
        end
    endtask

    // both domains reset together: asserted away from clock edges, held >= 3 edges of each clock
    task automatic do_reset(input integer extra);
        begin
            @(posedge wclk); #3.25;
            wrstn = 1'b0; rrstn = 1'b0;
            #1; check;
            wait_w(3); wait_r(3); wait_w(extra);
            @(posedge rclk); #3.25;
            wrstn = 1'b1; rrstn = 1'b1;
            #1; check;
        end
    endtask

    task automatic fill_full;
        begin
            rates(100, 0); wait_w(40);
        end
    endtask
    task automatic drain_all;
        begin
            rates(0, 100); wait_r(40);
        end
    endtask

    task automatic suite(input integer ph);
        integer j;
        begin
            // ---- reset, then idle ----
            rates(0, 0);
            do_reset(ph);
            wait_w(4); wait_r(4);
            // ---- reads while empty ----
            rates(0, 100); wait_r(12);
            rates(0, 0); wait_w(3);
            // ---- single transfers ----
            for (j = 0; j < 3; j = j + 1) begin
                wpulse; wait_w(1); wait_r(6);
                rpulse; wait_r(4); wait_w(3);
            end
            wpulse; wpulse; wait_w(6); wait_r(6);
            rpulse; rpulse; wait_r(4); wait_w(4);
            // ---- fill to full (writes continue while full) ----
            rates(100, 0); wait_w(40);
            wait_w(12);
            rates(0, 0); wait_w(4);
            // ---- drain to empty (reads continue while empty) ----
            rates(0, 100); wait_r(40);
            wait_r(12);
            rates(0, 0); wait_r(4);
            // ---- full -> one read -> write again -> ... ----
            rates(100, 0); wait_w(24);
            rates(100, 0); rpulse; wait_r(1); wait_w(8);
            rpulse; rpulse; wait_w(10); wait_r(4);
            rates(0, 100); wait_r(8);
            rates(100, 0); wait_w(30);
            rates(0, 100); wait_r(10);
            rates(0, 0); wait_w(4); wait_r(4);
            rates(0, 100); wait_r(40);
            rates(0, 0); wait_w(3);
            // ---- both sides active from empty / from half full ----
            rates(100, 100); wait_w(120);
            rates(0, 100); wait_r(30);
            rates(100, 0); wait_w(8); rates(100, 100); wait_w(120);
            rates(0, 100); wait_r(40);
            // ---- random traffic ----
            rates(30, 70); wait_w(250);
            rates(70, 30); wait_w(250);
            rates(50, 50); wait_w(300);
            rates(90, 90); wait_w(200);
            rates(15, 15); wait_w(120);
            rates(60, 60); wait_w(400);
            rates(5, 95);  wait_w(150);
            rates(95, 5);  wait_w(150);
            // ---- resets in the middle of traffic ----
            fill_full;
            do_reset(1);
            rates(100, 100); wait_w(30);
            drain_all;
            do_reset(0);
            rates(100, 30); wait_w(10);
            do_reset(2);                           // reset with activity during reset
            rates(80, 80); wait_w(60);
            rates(100, 0); wait_w(8);
            do_reset(0);
            rates(0, 100); wait_r(10);
            rates(50, 50); wait_w(120);
            fill_full;
            rates(0, 100); wait_r(5);
            do_reset(1);
            rates(0, 0); wait_w(5);
            rates(100, 0); wait_w(40);
            rates(0, 100); wait_r(40);
            rates(0, 0); wait_w(5); wait_r(5);
        end
    endtask

    integer ph;
    initial begin
        // ---------------- power-up: both resets asserted (after time 0 so the negedge is seen) ----------------
        #1;
        wrstn = 1'b0; rrstn = 1'b0;
        #30;
        chk_en = 1'b1;
        #1; check;
        #25;
        @(posedge rclk); #3.25;
        wrstn = 1'b1; rrstn = 1'b1;
        for (ph = 0; ph < 5; ph = ph + 1) begin
            case (ph)
                0: begin w_half = 5.0; r_half = 7.0; end
                1: begin w_half = 9.0; r_half = 4.0; end
                2: begin w_half = 6.0; r_half = 6.0; end
                3: begin w_half = 5.0; r_half = 4.0; end
                default: begin w_half = 4.0; r_half = 9.0; end
            endcase
            wait_w(4); wait_w(4);
            suite(ph);
        end
        rates(0, 0);
        wait_w(10); wait_r(10);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
