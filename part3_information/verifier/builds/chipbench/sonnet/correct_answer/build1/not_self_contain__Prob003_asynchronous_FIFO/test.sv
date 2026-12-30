`timescale 1ns/1ps
// ---- provided RAM, verbatim (the designer must not define it) ----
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

// ---- testbench ----
module tb;
    // Two unrelated clocks. Periods are changed between sub-runs (while both resets are asserted).
    // All edges of wclk lie on a 0.5 ns grid, all edges of rclk on that grid + 0.4 ns, so the two clocks
    // never have simultaneous edges (minimum separation 0.1 ns).
    real wper = 10.0, rper = 14.0;
    reg  wclk = 1'b0, rclk = 1'b0;
    initial forever #(wper/2.0) wclk = ~wclk;
    initial begin #0.4; forever #(rper/2.0) rclk = ~rclk; end

    reg        wrstn = 1'b1, rrstn = 1'b1;
    reg        winc  = 1'b0, rinc = 1'b0;
    reg  [7:0] wdata = 8'd0;
    wire       wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire [7:0] rdata_ref, rdata_dut;

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                     .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed_w = 32'h3003, seed_r = 32'h7007, seed_m = 32'h1234;

    // cmp_en  : both domains have been reset (state defined). Not compared while only one reset is
    //           asserted (the reset of one domain alone leaves the FIFO inconsistent: unspecified).
    // rd_valid: rdata (registered RAM output) is defined: after an accepted read, until the next reset
    //           or the next read attempt on an empty FIFO (what the RAM outputs then is unspecified).
    reg cmp_en   = 1'b0;
    reg rd_valid = 1'b0;

    // coverage counters (informational)
    integer cov_wfull = 0, cov_rempty = 0, cov_wacc = 0, cov_racc = 0, cov_wovf = 0, cov_rund = 0;

    // Flags are compared exactly: the prompt pins down the instant a flag rises (right after the edge that
    // fills / empties the FIFO) and how long a pointer change takes to reach the other domain (one edge of
    // its own clock + two edges of the other clock); a different synchroniser depth, or a registered flag
    // that reacts one edge late, is observably a different latency.
    task chk;
        reg bad;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                bad = 1'b0;
                if (wfull_dut  !== wfull_ref)  bad = 1'b1;
                if (rempty_dut !== rempty_ref) bad = 1'b1;
                if (rd_valid && (rdata_dut !== rdata_ref)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("ERR t=%0t wper=%0.1f rper=%0.1f : wfull dut=%b ref=%b  rempty dut=%b ref=%b  rdata dut=%h ref=%h (rd_valid=%b)",
                                 $time, wper, rper, wfull_dut, wfull_ref, rempty_dut, rempty_ref,
                                 rdata_dut, rdata_ref, rd_valid);
                end
            end
        end
    endtask

    // ------------------------------------------------------------------ write domain agent
    integer pw = 0;                  // probability (percent) of winc in a cycle
    integer wcnt = 0;
    real    tlw = 0.0;               // time of last wclk posedge
    always @(posedge wclk) begin
        tlw = $realtime;
        if (wrstn === 1'b1 && rrstn === 1'b1) begin
            if (wfull_ref === 1'b1) cov_wfull = cov_wfull + 1;
            if (winc === 1'b1 && wfull_ref === 1'b0) cov_wacc = cov_wacc + 1;
            if (winc === 1'b1 && wfull_ref === 1'b1) cov_wovf = cov_wovf + 1;
        end
    end
    always @(posedge wclk) begin
        #1 chk;                                   // T+1: just after the edge
        #1.25;                                    // T+2.25: glitch values (must not matter)
        winc = $random(seed_w); wdata = $random(seed_w);
        #1.75 chk;                                // T+4
        #(wper/2.0 - 2.75);                       // T+wper/2+1.25: values seen by the next edge
        wcnt = wcnt + 1;
        winc  = ({$random(seed_w)} % 100) < pw;
        wdata = ({$random(seed_w)} % 100) < 50 ? wcnt[7:0] : $random(seed_w);
        #0.5 chk;
        #(wper/2.0 - 2.75) chk;                   // T+wper-1: just before the next edge
    end

    // ------------------------------------------------------------------ read domain agent
    integer pr = 0;
    real    tlr = 0.0;
    always @(posedge rclk) begin
        tlr = $realtime;
        // bookkeeping with the values seen by this edge (before any non-blocking update)
        if (rrstn === 1'b0) rd_valid = 1'b0;
        else if (rinc === 1'b1 && rempty_ref === 1'b0) rd_valid = 1'b1;
        else if (rinc === 1'b1 && rempty_ref === 1'b1) rd_valid = 1'b0;
        if (wrstn === 1'b1 && rrstn === 1'b1) begin
            if (rempty_ref === 1'b1) cov_rempty = cov_rempty + 1;
            if (rinc === 1'b1 && rempty_ref === 1'b0) cov_racc = cov_racc + 1;
            if (rinc === 1'b1 && rempty_ref === 1'b1) cov_rund = cov_rund + 1;
        end
    end
    always @(posedge rclk) begin
        #1 chk;
        #1.25;
        rinc = $random(seed_r);
        #1.75 chk;
        #(rper/2.0 - 2.75);
        rinc = ({$random(seed_r)} % 100) < pr;
        #0.5 chk;
        #(rper/2.0 - 2.75) chk;
    end

    // ------------------------------------------------------------------ control helpers (main process)
    function safe_now(input real m);
        real dw, dr;
        begin
            dw = $realtime - tlw; dw = dw - wper * $floor(dw / wper);
            dr = $realtime - tlr; dr = dr - rper * $floor(dr / rper);
            safe_now = (dw > m) && (wper - dw > m) && (dr > m) && (rper - dr > m);
        end
    endfunction

    task wait_safe;
        begin
            while (!safe_now(0.3)) #0.1;
        end
    endtask

    // order: 0 wrstn first, 1 rrstn first, 2 both together; gap: time between the two assertions;
    // hold: edges of each clock with both resets low; both resets are released at the same instant.
    task global_reset(input integer order, input real gap, input integer hold, input real nw, input real nr);
        begin
            wait_safe;
            cmp_en = 1'b0;
            case (order)
                0: begin wrstn = 1'b0; #gap; wait_safe; rrstn = 1'b0; end
                1: begin rrstn = 1'b0; #gap; wait_safe; wrstn = 1'b0; end
                default: begin wrstn = 1'b0; rrstn = 1'b0; end
            endcase
            rd_valid = 1'b0;
            #0.5;                                   // asynchronous clears have propagated
            cmp_en = 1'b1;
            if (nw > 0.0) wper = nw;
            if (nr > 0.0) rper = nr;
            fork
                repeat (hold) @(posedge wclk);
                repeat (hold) @(posedge rclk);
            join
            wait_safe;
            wrstn = 1'b1; rrstn = 1'b1;
        end
    endtask

    function real maxper(input integer dummy);
        maxper = (wper > rper) ? wper : rper;
    endfunction

    task idle(input integer n);                    // n cycles of the slower clock without traffic
        begin pw = 0; pr = 0; #(n * maxper(0)); end
    endtask
    task phw(input integer w, input integer r, input integer n);   // n wclk cycles
        begin pw = w; pr = r; repeat (n) @(posedge wclk); end
    endtask
    task phr(input integer w, input integer r, input integer n);   // n rclk cycles
        begin pw = w; pr = r; repeat (n) @(posedge rclk); end
    endtask
    task wburst(input integer k);                  // exactly k consecutive winc=1 edges
        begin @(posedge wclk); pw = 100; repeat (k) @(posedge wclk); pw = 0; end
    endtask
    task rburst(input integer k);
        begin @(posedge rclk); pr = 100; repeat (k) @(posedge rclk); pr = 0; end
    endtask

    // ------------------------------------------------------------------ scenarios
    integer pwv [0:9];
    integer prv [0:9];
    integer a_i, b_i, d_i, k, ph, n, t, o, g;
    integer av [0:5];

    task scen(input integer v);
        begin
            // A) fresh FIFO: idle, underflow attempts, single write / read
            idle(6);
            phr(0, 100, 8);                       // read attempts on empty
            idle(4);
            wburst(1); idle(8); rburst(1); idle(8);
            wburst(2); idle(8); rburst(1); idle(8); rburst(2); idle(8);

            // B) fill to full, overflow attempts, drain, underflow attempts (twice, pointers keep wrapping)
            for (n = 0; n < 2; n = n + 1) begin
                phw(100, 0, 40);                  // 16 writes + 24 overflow attempts
                idle(8);
                phr(0, 100, 40);                  // 16 reads + 24 underflow attempts
                idle(8);
            end

            // C) bursts of every length around the boundaries, read back with +-
            for (k = 1; k <= 17; k = k + 1) begin
                wburst(k); idle(9);
                rburst(k + ((k % 3 == 0) ? 2 : 0)); idle(9);
            end
            for (k = 17; k >= 1; k = k - 1) begin
                wburst(k); idle(9);
                rburst(k - ((k % 4 == 0) ? 1 : 0)); idle(9);
                rburst(2); idle(5);
            end
            rburst(20); idle(9);

            // D) full / one-free / one-stored boundaries with single steps and latency waits
            wburst(15); idle(9); wburst(1); idle(9); wburst(1); idle(9);      // 15, 16, overflow attempt
            rburst(1); idle(9); wburst(1); idle(9); wburst(1); idle(9);        // free one, refill, overflow attempt
            rburst(15); idle(9); rburst(1); idle(9); rburst(1); idle(9);       // 1 left, empty, underflow attempt
            wburst(1); idle(9); rburst(1); idle(9);
            // slow read-out while a writer keeps trying: writes accepted exactly when wfull falls
            wburst(16); idle(9);
            for (k = 0; k < 12; k = k + 1) begin
                fork wburst(3); rburst(1); join
                idle(6);
            end
            rburst(20); idle(9);

            // E) simultaneous bursts of various lengths and start offsets
            av[0] = 1; av[1] = 2; av[2] = 5; av[3] = 16; av[4] = 17; av[5] = 21;
            for (a_i = 0; a_i < 6; a_i = a_i + 1)
                for (b_i = 0; b_i < 6; b_i = b_i + 1) begin
                    d_i = (a_i + 2 * b_i) % 4;
                    fork
                        wburst(av[a_i]);
                        begin repeat (d_i) @(posedge rclk); rburst(av[b_i]); end
                    join
                    idle(8);
                    rburst(20); idle(8);
                end

            // F) hovering at full / empty: the writer (reader) always tries
            phw(100, 25, 160); idle(8);
            phr(25, 100, 160); idle(8);
            phw(100, 60, 100); idle(8);
            phr(60, 100, 100); idle(8);
            phw(100, 100, 100); idle(8);
            phr(0, 100, 30); idle(4);

            // G) random pressure mixes
            for (ph = 0; ph < 10; ph = ph + 1) begin
                phw(pwv[ph], prv[ph], 120);
            end
            idle(6);
            phr(0, 100, 30); idle(4);
        end
    endtask

    // reset with both pointers at every position (0..33, i.e. beyond one wrap of the pointers) and a few entries stored
    task ptr_sweep(input integer v);
        integer kk, rem, mm;
        begin
            for (kk = 0; kk <= 33; kk = kk + 1) begin
                rem = kk;
                while (rem > 0) begin
                    mm = (rem > 16) ? 16 : rem;
                    wburst(mm); idle(9); rburst(mm); idle(9);
                    rem = rem - mm;
                end
                if (kk % 5 != 0) begin wburst(kk % 5); idle(4); end
                global_reset((kk + v) % 3, (kk % 2) ? 4.0 : 30.0, 4, 0.0, 0.0);
                wburst(3); idle(9); rburst(4); idle(9);
            end
        end
    endtask

    // reset scenarios: FIFO full / half / empty / active, various orders, gaps and hold lengths
    task rst_scen(input integer v);
        begin
            if (v == 0 || v == 3 || v == 4) ptr_sweep(v);
            for (o = 0; o < 3; o = o + 1)
                for (g = 0; g < 2; g = g + 1)
                    for (t = 0; t < 4; t = t + 1) begin
                        case (t)
                            0: begin phw(100, 0, 24); end                       // full
                            1: begin phw(100, 0, 8); idle(7); phr(0, 100, 3); idle(4); end   // partial
                            2: begin phw(60, 60, 10 + 3 * g + o); end          // active, in-flight pointers
                            default: begin phw(100, 0, 6); idle(8); phr(0, 100, 20); idle(8); end // empty
                        endcase
                        global_reset(o, (g == 0) ? 3.0 : 27.0, 4 + t % 2, 0.0, 0.0);
                        // immediately after the reset: read attempt, then fill / drain with new data only
                        pw = 0; pr = 100;
                        repeat (3) @(posedge rclk);
                        pr = 0;
                        phw(100, 0, 20 + t);                         // reaches full (+overflow attempts)
                        idle(8);
                        phr(30, 100, 30);                           // drain with some writes in between
                        idle(8);
                    end
            // reset right at the start of a burst and during simultaneous traffic
            for (k = 0; k < 6; k = k + 1) begin
                phw(100, 100, 7 + k);
                global_reset(k % 3, 5.0 * k, 4, 0.0, 0.0);
                phw(100, 100, 25);
                idle(8);
                phr(0, 100, 30); idle(8);
            end
        end
    endtask

    integer sub;
    real subw [0:5];
    real subr [0:5];

    initial begin
        pwv[0] = 50; prv[0] = 50;   pwv[1] = 80; prv[1] = 30;
        pwv[2] = 30; prv[2] = 80;   pwv[3] = 95; prv[3] = 95;
        pwv[4] = 10; prv[4] = 10;   pwv[5] = 100; prv[5] = 50;
        pwv[6] = 50; prv[6] = 100;  pwv[7] = 60; prv[7] = 55;
        pwv[8] = 55; prv[8] = 60;   pwv[9] = 100; prv[9] = 100;
        subw[0] = 10.0; subr[0] = 14.0;
        subw[1] = 14.0; subr[1] = 10.0;
        subw[2] = 10.0; subr[2] = 10.2;     // nearly equal: relative phase drifts through all alignments
        subw[3] = 10.0; subr[3] = 46.0;     // fast writer, slow reader
        subw[4] = 46.0; subr[4] = 10.0;     // slow writer, fast reader
        subw[5] = 17.0; subr[5] = 11.0;

        #60;                                 // both clocks running
        // power-up reset (both domains, with active inputs that must be ignored)
        pw = 100; pr = 100;
        global_reset(2, 0.0, 5, subw[0], subr[0]);

        for (sub = 0; sub < 6; sub = sub + 1) begin
            if (sub > 0) global_reset(sub % 3, 7.0, 6, subw[sub], subr[sub]);
            scen(sub);
            rst_scen(sub);
        end
        idle(10);
        #3 $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("cov: wfull_edges=%0d rempty_edges=%0d wacc=%0d racc=%0d wovf=%0d rund=%0d",
                 cov_wfull, cov_rempty, cov_wacc, cov_racc, cov_wovf, cov_rund);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
