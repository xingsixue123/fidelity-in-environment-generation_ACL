`timescale 1ns/1ps

// Asynchronous FIFO testbench (WIDTH=8, DEPTH=16: the design's default parameters, no overrides).
//  * wclk and rclk are unrelated clocks whose periods are changed during the run (10/14, 14/10, 10/10, 10/7 ... ns).
//  * write-side inputs change 1 ns after a wclk rising edge, read-side inputs 1 ns after an rclk rising edge;
//    resets are asserted / released at arbitrary offsets (asynchronously).
//  * wfull, rempty and rdata are compared four times per cycle of EACH clock (+0.5, +2, half period +0.5 and
//    period -0.5 ns after the rising edge), so flag assertion and the delayed deassertion are graded cycle-exactly.
//    A reference bit that is X (rdata before the first read) matches anything.
module tb;
    real wper = 10.0, rper = 14.0;
    reg wclk = 1'b0, rclk = 1'b0;
    initial begin forever begin #(wper/2.0) wclk = ~wclk; end end
    initial begin #1.7; forever begin #(rper/2.0) rclk = ~rclk; end end

    reg        wrstn, rrstn;
    reg        winc = 1'b0, rinc = 1'b0;
    reg  [7:0] wdata = 8'h00;
    wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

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
        if (bad_bits(wfull_ref, wfull_dut, 1))   begin e = 1'b1; err_wfull++;  end
        if (bad_bits(rempty_ref, rempty_dut, 1)) begin e = 1'b1; err_rempty++; end
        if (bad_bits(rdata_ref, rdata_dut, 8))   begin e = 1'b1; err_rdata++;  end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge wclk) begin
        #0.5 check();
        #1.5 check();
        #(wper/2.0 - 1.5) check();
        #(wper/2.0 - 1.0) check();
    end
    always @(posedge rclk) begin
        #0.5 check();
        #1.5 check();
        #(rper/2.0 - 1.5) check();
        #(rper/2.0 - 1.0) check();
    end

    // ---------------- deterministic pseudo random numbers ----------------
    reg [31:0] lfsr = 32'h2f6e2b1d;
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

    // ---------------- traffic generators (one per clock domain) ----------------
    integer wprob = 0, rprob = 0;       // percent probability of winc / rinc in a cycle
    integer wburst = 0, rburst = 0;     // forced consecutive winc / rinc cycles

    always @(posedge wclk) begin
        #1;
        if (wburst > 0) begin winc = 1'b1; wburst = wburst - 1; end
        else winc = (((rnd(0) >> 9) % 100) < wprob);
        wdata = rnd(0) >> 5;
    end
    always @(posedge rclk) begin
        #1;
        if (rburst > 0) begin rinc = 1'b1; rburst = rburst - 1; end
        else rinc = (((rnd(0) >> 9) % 100) < rprob);
    end

    task automatic wcyc(input int n); begin repeat (n) @(posedge wclk); end endtask
    task automatic rcyc(input int n); begin repeat (n) @(posedge rclk); end endtask
    task automatic setclk(input real w, input real r); begin wper = w; rper = r; end endtask

    // reset both domains: asserted between edges at skewed times, traffic during part of the reset,
    // released at skewed times with the interface idle (nothing in flight when the resets are released)
    task automatic do_reset(input int busy, input int hold);
        begin
            @(posedge wclk); #3.3 wrstn = 1'b0;
            #1.2 rrstn = 1'b0;
            if (busy) begin wprob = 100; rprob = 100; end
            wcyc(hold);
            wprob = 0; rprob = 0; wburst = 0; rburst = 0;
            wcyc(2); rcyc(2);
            @(posedge rclk); #2.4 rrstn = 1'b1;
            @(posedge wclk); #4.1 wrstn = 1'b1;
            wcyc(3); rcyc(4);
        end
    endtask

    task automatic fill(input int n);  begin wprob = 100; rprob = 0;   wcyc(n); wprob = 0; end endtask
    task automatic drain(input int n); begin rprob = 100; wprob = 0;   rcyc(n); rprob = 0; end endtask
    task automatic rphase(input int n, input int pw, input int pr);
        begin wprob = pw; rprob = pr; wcyc(n); wprob = 0; rprob = 0; end
    endtask

    // single write / single read operations separated by random gaps (flag latency is graded for every phase relation)
    task automatic singles(input int n);
        int i;
        begin
            wprob = 0; rprob = 0;
            for (i = 0; i < n; i++) begin
                wburst = 1;  wcyc(3 + ((rnd(0) >> 7) % 12));
                rburst = 1;  rcyc(3 + ((rnd(0) >> 7) % 12));
            end
            wcyc(8); rcyc(8);
        end
    endtask

    // boundary scenario: exactly DEPTH-1, DEPTH, DEPTH+1 writes, then single reads / writes around full and empty
    task automatic boundary;
        int i;
        begin
            wprob = 0; rprob = 0;
            wburst = 15; wcyc(40);
            wburst = 1;  wcyc(6);              // 16th write -> full
            wburst = 3;  wcyc(10);             // writes while full are ignored
            for (i = 0; i < 4; i++) begin
                rburst = 1; rcyc(8);           // one read: wfull falls only after the synchronised pointer arrives
                wburst = 2; wcyc(8);           // refill (second write is ignored when full again)
            end
            rburst = 15; rcyc(40);
            rburst = 1;  rcyc(10);             // last read -> empty
            rburst = 4;  rcyc(10);             // reads while empty are ignored
            wburst = 1;  wcyc(3);
            rburst = 3;  rcyc(12);
            for (i = 0; i < 3; i++) begin
                wburst = 2; wcyc(1); rburst = 2; rcyc(8);   // simultaneous-ish write/read pressure at the empty boundary
            end
            wcyc(8); rcyc(8);
        end
    endtask

    task automatic scenario(input real w, input real r, input int with_reset);
        begin
            setclk(w, r);
            wcyc(4); rcyc(4);
            boundary;
            fill(50);  wcyc(20); rcyc(20);
            drain(60); rcyc(20); wcyc(20);
            singles(18);
            fill(40);  wcyc(10);
            drain(14); rcyc(6);
            rphase(300, 50, 50);
            rphase(250, 90, 20);
            rphase(250, 20, 90);
            rphase(200, 95, 95);
            rphase(150, 8, 8);
            rphase(200, 100, 100);
            if (with_reset) begin
                fill(40); wcyc(12); rcyc(12);
                do_reset(1, 4);                     // reset while full, with traffic during the reset
                rcyc(3);
                drain(6);                           // empty after reset, rdata holds its last value
                fill(9); wcyc(6); rcyc(8);          // half-full ...
                do_reset(0, 3);                     // ... and reset again
                drain(5);
                singles(4);
                rphase(150, 60, 60);
                wcyc(2); rcyc(10);
                do_reset(0, 2);                     // reset while (nearly) empty
                rphase(120, 40, 70);
            end
            drain(40); rcyc(10); wcyc(10);
        end
    endtask

    // ---------------- stimulus ----------------
    initial begin
        wrstn = 1'b1; rrstn = 1'b1;
        #2.0 wrstn = 1'b0;                 // genuine asynchronous assertions before the first clock edges
        #1.5 rrstn = 1'b0;
        wprob = 100; rprob = 100;          // traffic while in reset must be ignored
        wcyc(3);
        wprob = 0; rprob = 0;
        wcyc(2); rcyc(2);
        @(posedge rclk); #1.9 rrstn = 1'b1;
        @(posedge wclk); #3.7 wrstn = 1'b1;
        wcyc(5); rcyc(6);
        // read while empty
        rprob = 100; rcyc(6); rprob = 0;
        scenario(10.0, 14.0, 1);
        scenario(14.0, 10.0, 1);
        scenario(10.0, 10.0, 0);
        scenario(10.0, 7.0, 1);
        scenario(7.0, 10.0, 0);
        scenario(9.0, 13.0, 1);
        scenario(13.0, 9.0, 0);
        scenario(7.0, 25.0, 1);
        scenario(25.0, 7.0, 0);
        scenario(11.0, 11.0, 0);
        scenario(12.0, 8.0, 1);
        scenario(8.0, 12.0, 0);
        wcyc(5); rcyc(5);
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
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
