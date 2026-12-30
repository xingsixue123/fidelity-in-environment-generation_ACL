`timescale 1ns/1ps

// Synchronous FIFO testbench.
//  * clk rising edges at 5,15,25... ns; stimulus applied 1 ns after a rising edge (resets also at other offsets).
//  * Three FIFO instances are compared: default parameters (WIDTH=8, DEPTH=16, the graded main instance),
//    WIDTH=8/DEPTH=4 and WIDTH=8/DEPTH=32 (named parameter overrides WIDTH and DEPTH).
//  * wfull, rempty and rdata of every instance are compared 4 times per clock cycle (+0.5, +2, +5.5, +9.5 ns
//    after the rising edge). A reference bit that is X (rdata before the first read) matches anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        winc, rinc;
    reg  [7:0] wdata;

    wire       wfull_ref0, rempty_ref0, wfull_dut0, rempty_dut0;
    wire       wfull_ref1, rempty_ref1, wfull_dut1, rempty_dut1;
    wire       wfull_ref2, rempty_ref2, wfull_dut2, rempty_dut2;
    wire [7:0] rdata_ref0, rdata_dut0, rdata_ref1, rdata_dut1, rdata_ref2, rdata_dut2;

    // main instance: no parameter overrides (WIDTH=8, DEPTH=16)
    RefModule ref0 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_ref0), .rempty(rempty_ref0), .rdata(rdata_ref0));
    TopModule dut0 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_dut0), .rempty(rempty_dut0), .rdata(rdata_dut0));
    // DEPTH = 4
    RefModule #(.WIDTH(8), .DEPTH(4)) ref1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_ref1), .rempty(rempty_ref1), .rdata(rdata_ref1));
    TopModule #(.WIDTH(8), .DEPTH(4)) dut1 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_dut1), .rempty(rempty_dut1), .rdata(rdata_dut1));
    // DEPTH = 32
    RefModule #(.WIDTH(8), .DEPTH(32)) ref2 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_ref2), .rempty(rempty_ref2), .rdata(rdata_ref2));
    TopModule #(.WIDTH(8), .DEPTH(32)) dut2 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                    .wfull(wfull_dut2), .rempty(rempty_dut2), .rdata(rdata_dut2));

    integer errors = 0, samples = 0;
    integer err_wfull = 0, err_rempty = 0, err_rdata = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits({wfull_ref2, wfull_ref1, wfull_ref0}, {wfull_dut2, wfull_dut1, wfull_dut0}, 3)) begin e = 1'b1; err_wfull++; end
        if (bad_bits({rempty_ref2, rempty_ref1, rempty_ref0}, {rempty_dut2, rempty_dut1, rempty_dut0}, 3)) begin e = 1'b1; err_rempty++; end
        if (bad_bits({rdata_ref2, rdata_ref1, rdata_ref0}, {rdata_dut2, rdata_dut1, rdata_dut0}, 24)) begin e = 1'b1; err_rdata++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- deterministic pseudo random numbers ----------------
    reg [31:0] lfsr = 32'h1badf00d;
    function automatic [31:0] rnd(input int dummy);
        reg [31:0] x;
        begin
            x = lfsr;
            x = x ^ (x << 13);
            x = x ^ (x >> 17);
            x = x ^ (x << 5);
            lfsr = x;
            rnd = x;
        end
    endfunction

    // ---------------- stimulus ----------------
    reg [7:0] dcnt = 8'h11;

    task automatic step;              // advance to 1 ns after the next rising edge
        begin @(posedge clk); #1; end
    endtask

    task automatic put(input w, input r);     // one cycle of traffic with fresh distinct data
        begin
            winc = w; rinc = r;
            dcnt = dcnt + 8'd29;
            wdata = dcnt;
            step;
        end
    endtask

    task automatic burst(input int n, input w, input r);
        begin repeat (n) put(w, r); end
    endtask

    task automatic rand_phase(input int n, input int pw, input int pr);
        int i;
        begin
            for (i = 0; i < n; i++) begin
                winc  = ((rnd(0) >> 8) % 100) < pw;
                rinc  = ((rnd(0) >> 8) % 100) < pr;
                wdata = rnd(0) >> 3;
                step;
            end
        end
    endtask

    initial begin
        rst_n = 1'b1; winc = 1'b0; rinc = 1'b0; wdata = 8'h00;
        #2 rst_n = 1'b0;                       // genuine asynchronous assertion before the first edge
        @(posedge clk); #1;
        winc = 1'b1; rinc = 1'b1; wdata = 8'hA5;  // traffic while in reset must be ignored
        step; step;
        winc = 1'b0; rinc = 1'b0;
        step;
        rst_n = 1'b1;                          // release just after a rising edge
        step;

        // ---- read while empty (nothing stored yet), then simultaneous read+write while empty ----
        burst(4, 1'b0, 1'b1);
        burst(2, 1'b0, 1'b0);
        burst(1, 1'b1, 1'b1);                  // empty: only the write takes effect
        burst(1, 1'b0, 1'b0);
        burst(1, 1'b0, 1'b1);                  // read it back -> empty again
        burst(2, 1'b0, 1'b1);
        burst(1, 1'b1, 1'b1);                  // empty again: write only
        burst(1, 1'b1, 1'b1);                  // now simultaneous read+write with 1 entry
        burst(1, 1'b1, 1'b1);
        burst(3, 1'b0, 1'b1);                  // drain, then read while empty

        // ---- fill past full (all three depths), keep writing while full ----
        burst(40, 1'b1, 1'b0);
        // write+read while full: only the read takes effect
        burst(1, 1'b1, 1'b1);
        burst(1, 1'b0, 1'b0);
        burst(1, 1'b1, 1'b0);                  // refill the freed entry
        burst(2, 1'b1, 1'b1);                  // full again: read only, then write+read
        burst(3, 1'b1, 1'b0);
        // drain past empty, keep reading while empty
        burst(40, 1'b0, 1'b1);
        burst(3, 1'b0, 1'b1);
        // interleaved single operations around the full/empty boundaries
        repeat (6) begin
            burst(37, 1'b1, 1'b0);
            burst(1, 1'b0, 1'b1);
            burst(1, 1'b1, 1'b0);
            burst(1, 1'b1, 1'b1);
            burst(1, 1'b0, 1'b1);
            burst(1, 1'b1, 1'b0);
            burst(2, 1'b0, 1'b0);
            burst(5, 1'b0, 1'b1);
            burst(1, 1'b1, 1'b1);
            burst(40, 1'b0, 1'b1);
            burst(1, 1'b1, 1'b0);
            burst(1, 1'b1, 1'b1);
            burst(1, 1'b0, 1'b1);
            burst(1, 1'b0, 1'b1);
        end

        // ---- mid-run reset while full (asserted between edges) ----
        burst(40, 1'b1, 1'b0);
        #3 rst_n = 1'b0;                       // +4 ns after the edge: flags must clear before the next edge
        step; step;
        winc = 1'b1; rinc = 1'b1;
        step;
        winc = 1'b0; rinc = 1'b0;
        #2 rst_n = 1'b1;                       // release between edges
        step; step;
        burst(5, 1'b0, 1'b1);                  // empty after reset: reads ignored, rdata holds its last value
        burst(20, 1'b1, 1'b0);
        burst(20, 1'b0, 1'b1);
        // mid-run reset while half full / while empty, with very short pulses
        burst(7, 1'b1, 1'b0);
        #2 rst_n = 1'b0;
        #1 rst_n = 1'b1;                       // reset pulse that covers no clock edge
        step;
        burst(2, 1'b0, 1'b1);
        burst(9, 1'b1, 1'b0);
        rst_n = 1'b0;                          // reset pulse covering a clock edge
        step;
        rst_n = 1'b1;
        burst(3, 1'b1, 1'b1);
        burst(12, 1'b0, 1'b1);
        #4 rst_n = 1'b0;
        #3 rst_n = 1'b1;
        step;
        burst(35, 1'b1, 1'b0);
        burst(36, 1'b0, 1'b1);

        // ---- random traffic with different write/read pressure ----
        rand_phase(500, 50, 50);
        rand_phase(400, 80, 20);
        rand_phase(400, 20, 80);
        rand_phase(300, 95, 95);
        rand_phase(300, 60, 40);
        rand_phase(300, 40, 60);
        rand_phase(200, 100, 100);
        rand_phase(200, 10, 90);
        rand_phase(200, 90, 10);
        rand_phase(400, 50, 50);
        // random reset in the middle of random traffic
        rst_n = 1'b0; step; step; rst_n = 1'b1;
        rand_phase(300, 70, 30);
        #3 rst_n = 1'b0;
        #4 rst_n = 1'b1;
        rand_phase(300, 30, 70);
        burst(40, 1'b1, 1'b0);
        burst(40, 1'b0, 1'b1);
        burst(4, 1'b0, 1'b0);
        $finish;
    end

    final begin
        if (err_wfull)  $display("Hint: Output 'wfull' has %0d mismatching samples.", err_wfull);
        else            $display("Hint: Output 'wfull' has no mismatches.");
        if (err_rempty) $display("Hint: Output 'rempty' has %0d mismatching samples.", err_rempty);
        else            $display("Hint: Output 'rempty' has no mismatches.");
        if (err_rdata)  $display("Hint: Output 'rdata' has %0d mismatching samples.", err_rdata);
        else            $display("Hint: Output 'rdata' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
