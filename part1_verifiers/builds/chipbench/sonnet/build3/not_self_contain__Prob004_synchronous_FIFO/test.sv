`timescale 1ns/1ps
// The provided dual-port RAM (candidates must NOT define it; it is supplied here).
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

// Testbench: synchronous FIFO, WIDTH=8, DEPTH=16 (default parameters).
//  * wfull / rempty compared at every sample (they must follow the occupancy right after each clock edge).
//  * rdata compared only in the clock cycle that follows an edge where a read was accepted (rinc && !rempty).
//  * reset type (sync/async) is not specified: while rst_n has been low for less than one clock edge the
//    compare is masked; after the first edge with rst_n low everything is compared again.
module tb;
    reg        clk = 0;
    reg        rst_n;
    reg        winc, rinc;
    reg  [7:0] wdata;
    wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    always #5 clk = ~clk;  // posedge at 5, 15, 25...

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     mask    = 0;
    reg     rwin    = 0;   // previous edge accepted a read -> rdata must hold the entry read

    always @(posedge clk) begin
        rwin <= rinc && !rempty_ref && rst_n;
        #1 mask = 0;
    end

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                if ({wfull_ref, rempty_ref} !== {wfull_dut, rempty_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t flags: exp wfull=%b rempty=%b got wfull=%b rempty=%b (winc=%b rinc=%b)",
                                 $time, wfull_ref, rempty_ref, wfull_dut, rempty_dut, winc, rinc);
                end else if (rwin && (rdata_ref !== rdata_dut)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rdata: exp %h got %h", $time, rdata_ref, rdata_dut);
                end
            end
        end
    end

    reg [31:0] lfsr = 32'h2468ace1;
    function [31:0] rnd(input dummy);
        begin
            lfsr = lfsr ^ (lfsr << 13);
            lfsr = lfsr ^ (lfsr >> 17);
            lfsr = lfsr ^ (lfsr << 5);
            rnd  = lfsr;
        end
    endfunction

    reg [7:0] dcnt = 8'h10;
    // one cycle: new inputs 2 ns after the posedge (wdata is random when not writing, to expose sloppy designs)
    task cyc(input w, input r);
        begin
            @(posedge clk); #2;
            winc = w; rinc = r;
            if (w) begin dcnt = dcnt + 8'd37; wdata = dcnt; end
            else wdata = rnd(0);
        end
    endtask

    // random cycle with write probability pw/16 and read probability pr/16
    task rcyc(input integer pw, input integer pr);
        reg [31:0] x;
        begin
            x = rnd(0);
            cyc(x[3:0] < pw, x[11:8] < pr);
        end
    endtask

    task do_reset(input integer ncycles);
        integer k;
        begin
            @(posedge clk); #2.25;
            rst_n = 0; mask = 1;
            for (k = 0; k < ncycles; k = k + 1) @(posedge clk);
            #2.25 rst_n = 1;
        end
    endtask

    integer i, j, p, q;
    initial begin
        rst_n = 1; winc = 0; rinc = 0; wdata = 0;
        #3.25 rst_n = 0; mask = 1;
        repeat (2) @(posedge clk);
        #2.25 rst_n = 1;
        #1 chk = 1;
        repeat (3) cyc(0, 0);
        // read from empty FIFO, repeatedly
        repeat (5) cyc(0, 1);
        // single write, single read
        cyc(1, 0); cyc(0, 0); cyc(0, 1); cyc(0, 1); cyc(0, 0);
        // write+read together in the empty FIFO (read must be refused, write accepted)
        cyc(1, 1); cyc(0, 0); cyc(0, 1); cyc(0, 0);
        // fill completely, keep writing while full with changing data
        for (i = 0; i < 24; i = i + 1) cyc(1, 0);
        cyc(0, 0); cyc(0, 0);
        // drain completely, keep reading while empty
        for (i = 0; i < 24; i = i + 1) cyc(0, 1);
        cyc(0, 0);
        // fill again, then simultaneous read/write at full (read frees one slot, write refused that cycle)
        for (i = 0; i < 16; i = i + 1) cyc(1, 0);
        for (i = 0; i < 6; i = i + 1) cyc(1, 1);
        for (i = 0; i < 4; i = i + 1) cyc(1, 0);
        for (i = 0; i < 20; i = i + 1) cyc(0, 1);
        // steady state at level 1 (read and write every cycle) and at levels near full
        cyc(1, 0);
        for (i = 0; i < 40; i = i + 1) cyc(1, 1);
        for (i = 0; i < 14; i = i + 1) cyc(1, 0);
        for (i = 0; i < 40; i = i + 1) cyc(1, 1);
        for (i = 0; i < 3; i = i + 1) cyc(1, 0);
        for (i = 0; i < 40; i = i + 1) cyc(1, 1);
        for (i = 0; i < 20; i = i + 1) cyc(0, 1);
        // random traffic with different write/read rates (pointers wrap many times)
        for (p = 1; p <= 16; p = p + 3)
            for (q = 1; q <= 16; q = q + 3)
                for (i = 0; i < 120; i = i + 1) rcyc(p, q);
        // reset in the middle of operation: FIFO full, FIFO half full, FIFO empty, random traffic
        for (j = 0; j < 24; j = j + 1) begin
            for (i = 0; i < 20 + 3 * j; i = i + 1) cyc(1, 0);          // full (or nearly)
            for (i = 0; i < (j % 7); i = i + 1) cyc(0, 1);
            if (j % 3 == 0) rcyc(8, 8);
            do_reset(1 + (j % 3));
            // after reset: must be empty again, old data gone
            for (i = 0; i < 3; i = i + 1) cyc(0, 1);
            for (i = 0; i < 5; i = i + 1) cyc(1, 0);
            for (i = 0; i < 8; i = i + 1) cyc(0, 1);
            for (i = 0; i < 60; i = i + 1) rcyc(1 + (j % 12), 1 + ((j * 5) % 12));
            // reset asserted while reads and writes are being requested
            @(posedge clk); #2; winc = 1; rinc = 1;
            do_reset(1);
            for (i = 0; i < 40; i = i + 1) rcyc(9, 9);
        end
        // long random traffic
        for (i = 0; i < 6000; i = i + 1) begin
            if (i % 500 < 150)      rcyc(12, 6);
            else if (i % 500 < 300) rcyc(6, 12);
            else                    rcyc(8, 8);
        end
        for (i = 0; i < 30; i = i + 1) cyc(0, 1);
        @(posedge clk); #8;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
