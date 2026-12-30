`timescale 1ns/1ps
// Testbench for the asynchronous FIFO (TopModule vs RefModule), several clock-ratio phases.
// Race-freedom: wclk rising edges lie on a 1 ns grid (5 + integer), rclk rising edges on a grid shifted by 0.37 ns
// (periods are always integer ns and are only changed at rising edges), all stimulus is driven 1 ns after the
// rising edge of the *own* clock and all samples are taken at fixed offsets after / before the own edges, so no
// sample or input change ever coincides with an edge of the other clock (>= 0.13 ns away).
// - wfull / rempty / rdata of both models are compared 4x per period of each clock (always all three outputs)
// - resets: wrstn/rrstn are asynchronous (pinned by the prompt) -> outputs are compared immediately after
//   asserting them between edges. Both resets are asserted together (held >= 4 edges of both clocks) and released
//   at different times (write first / read first / together); writes are suppressed while only wrstn is released.
// - rdata (registered RAM output, not reset by the supplied RAM) is compared only after a read was accepted since the
//   last rrstn assertion; afterwards it must hold its value until the next accepted read.
module tb;
    real wper_nxt = 10.0, rper_nxt = 10.0;     // clock periods, picked up at the next rising edge
    real wper = 10.0, rper = 10.0;
    reg  wclk = 0, rclk = 0;

    reg        wrstn = 1, rrstn = 1;
    reg        winc = 0, rinc = 0;
    reg  [7:0] wdata = 0;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    integer errors = 0, samples = 0;
    reg en_cmp = 0;
    reg rvalid = 0;

    task automatic chk(input integer tag);
        reg ok;
        begin
            if (en_cmp) begin
                samples = samples + 1;
                ok = (wfull_r === wfull_d) && (rempty_r === rempty_d) && (!rvalid || (rdata_r === rdata_d));
                if (!ok) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("MISMATCH t=%0t tag=%0d wfull %b/%b rempty %b/%b rdata %h/%h (rvalid=%b)",
                                 $time, tag, wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, rvalid);
                end
            end
        end
    endtask

    // ---------------- clocks (with sampling at fixed offsets from the own rising edge) ----------------
    initial begin : wclk_gen
        #5.0;
        forever begin
            wper = wper_nxt;
            wclk = 1;
            #0.5 chk(1);
            #1.0 chk(2);
            #1.5 chk(3);
            #(wper/2.0 - 3.0) wclk = 0;
            #(wper/2.0 - 0.5) chk(4);
            #0.5;
        end
    end

    initial begin : rclk_gen
        #5.37;
        forever begin
            rper = rper_nxt;
            rclk = 1;
            if (rrstn && rinc && !rempty_r) rvalid = 1;      // accepted read (pre-edge flag of the reference)
            #0.5 chk(5);
            #1.0 chk(6);
            #1.5 chk(7);
            #(rper/2.0 - 3.0) rclk = 0;
            #(rper/2.0 - 0.5) chk(8);
            #0.5;
        end
    end

    always @(negedge rrstn) rvalid = 0;

    // ---------------- per-domain stimulus drivers (1 ns after the own rising edge) ----------------
    integer wmode = 0, pw = 50;     // 0 idle, 1 always, 2 random with pw percent
    integer rmode = 0, pr = 50;
    always @(posedge wclk) begin
        #1.0;
        winc  = (wmode == 1 || (wmode == 2 && (($urandom % 100) < pw))) && !(wrstn && !rrstn);
        wdata = $urandom;
    end
    always @(posedge rclk) begin
        #1.0;
        rinc  = (rmode == 1 || (rmode == 2 && (($urandom % 100) < pr)));
    end

    // ---------------- master helpers ----------------
    task automatic wcyc(input integer n); repeat (n) @(posedge wclk); endtask
    task automatic rcyc(input integer n); repeat (n) @(posedge rclk); endtask
    task automatic setper(input real tw, input real tr); begin wper_nxt = tw; rper_nxt = tr; end endtask
    task automatic traffic(input integer wm, input integer pw_, input integer rm, input integer pr_);
        begin wmode = wm; pw = pw_; rmode = rm; pr = pr_; end
    endtask

    // release the (asserted) resets: v=0 wrstn first, v=1 rrstn first, v=2 together
    task automatic release_resets(input integer v, input integer gap);
        begin
            if (v == 0) begin
                @(posedge wclk); #2.0 wrstn = 1;
                rcyc(gap); #2.0 rrstn = 1;
            end else if (v == 1) begin
                @(posedge rclk); #2.0 rrstn = 1;
                wcyc(gap); #2.0 wrstn = 1;
            end else begin
                @(posedge wclk); #4.0 wrstn = 1; rrstn = 1;
            end
        end
    endtask

    // asynchronous assertion of both resets between edges, hold, release
    task automatic do_reset(input integer v, input integer gap, input integer hold);
        begin
            @(posedge wclk); #3.0;
            wrstn = 0; rrstn = 0;
            #0.2 chk(20);
            #0.3 chk(21);
            wcyc(hold); rcyc(hold);
            release_resets(v, gap);
            #0.2 chk(22);
        end
    endtask

    task automatic wpulse(input integer n);       // exactly n write cycles
        begin @(posedge wclk); wmode = 1; wcyc(n); wmode = 0; end
    endtask
    task automatic rpulse(input integer n);       // exactly n read cycles
        begin @(posedge rclk); rmode = 1; rcyc(n); rmode = 0; end
    endtask

    integer i, k, v;

    task automatic run_phase(input real tw, input real tr, input integer rv);
        begin
            traffic(0, 50, 0, 50);
            setper(tw, tr);
            wcyc(3); rcyc(3);
            // mid-run reset (also covers: from idle / from whatever state the previous phase left)
            do_reset(rv, 1 + (rv % 3), 4);
            wcyc(8); rcyc(4);

            // A) single writes into an empty FIFO, delayed single reads
            for (i = 0; i < 5; i = i + 1) begin
                wpulse(1);
                wcyc(2 + i); rcyc(12);
                rpulse(1);
                rcyc(1 + i); wcyc(6);
                rpulse(1);                                  // underflow attempt (empty)
                rcyc(10); wcyc(6);
            end
            // B) reader always on, sparse single writes (data picked up as soon as it becomes visible)
            traffic(0, 50, 1, 50);
            for (i = 0; i < 12; i = i + 1) begin wpulse(1); wcyc(5 + (i % 4) * 3); rcyc(8); end
            traffic(0, 50, 0, 50);
            wcyc(4); rcyc(10);

            // C) fill to full, overflow attempts, hold, drain, underflow attempts
            traffic(1, 50, 0, 50);
            wcyc(45); rcyc(8);
            traffic(0, 50, 0, 50);
            wcyc(6); rcyc(6);
            traffic(0, 50, 1, 50);
            rcyc(45); wcyc(20);
            traffic(0, 50, 0, 50);
            wcyc(6); rcyc(6);

            // D) fill, then stream with simultaneous reads and writes at full / empty / middle
            traffic(1, 50, 0, 50); wcyc(30);
            traffic(1, 50, 1, 50); wcyc(120); rcyc(20);
            traffic(0, 50, 1, 50); rcyc(50);
            traffic(1, 50, 1, 50); wcyc(100); rcyc(100);
            traffic(0, 50, 0, 50); wcyc(5); rcyc(5);

            // E) random traffic with different rates (many pointer wraps)
            traffic(2, 50, 2, 50);  wcyc(300);
            traffic(2, 90, 2, 10);  wcyc(300);
            traffic(2, 10, 2, 90);  wcyc(300);
            traffic(2, 100, 2, 100); wcyc(250);
            traffic(2, 30, 2, 30);  wcyc(250);
            traffic(2, 100, 2, 45); wcyc(250);
            traffic(2, 45, 2, 100); wcyc(250);
            traffic(2, 75, 2, 75);  wcyc(250);
            traffic(2, 5, 2, 5);    wcyc(150);

            // F) resets in the middle of traffic / in different fill states
            for (k = 0; k < 8; k = k + 1) begin
                case (k % 4)
                    0: traffic(2, 90, 2, 15);       // mostly full
                    1: traffic(2, 15, 2, 90);       // mostly empty
                    2: traffic(2, 60, 2, 60);
                    default: traffic(1, 50, 1, 50); // streaming
                endcase
                wcyc(30 + ($urandom % 60)); rcyc(2 + ($urandom % 4));
                do_reset((rv + k) % 3, 1 + (k % 3), 4 + (k % 2));
                traffic(2, 70, 2, 70);
                wcyc(40 + ($urandom % 40)); rcyc(5);
            end
            // reset while completely full, then immediate refill and drain
            traffic(1, 50, 0, 50); wcyc(40);
            do_reset((rv + 1) % 3, 2, 5);
            traffic(1, 50, 0, 50); wcyc(35);
            traffic(0, 50, 1, 50); rcyc(40);
            traffic(0, 50, 0, 50); wcyc(5); rcyc(5);
        end
    endtask

    initial begin
        // initial reset: genuine falling edge at 1 ns, held through several edges of both clocks
        #1.0 wrstn = 0; rrstn = 0;
        winc = 0; rinc = 0;
        wcyc(5); rcyc(5);
        en_cmp = 1;
        wcyc(2); rcyc(2);
        release_resets(2, 0);
        wcyc(6); rcyc(3);

        run_phase(10, 13, 0);
        run_phase(13, 10, 1);
        run_phase(10, 10, 2);
        run_phase(7, 20, 0);
        run_phase(20, 7, 1);
        run_phase(9, 8, 2);
        run_phase(11, 29, 1);
        run_phase(29, 11, 0);
        run_phase(8, 9, 2);
        run_phase(16, 7, 0);
        traffic(0, 50, 0, 50);
        wcyc(10); rcyc(10);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
