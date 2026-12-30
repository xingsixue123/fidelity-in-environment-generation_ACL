`timescale 1ns/1ps
// Testbench: inputs change after clock edges only (data gets a random "noise" value at +1ns and its final value at +7ns),
// reset is driven in many styles (sync-like, mid-cycle assert/release, glitches that touch no clock edge).
// Outputs compared at +2.5, +4.5, +6.5, +8.5, +9.5 ns after every posedge.
// No leniency: reset is asynchronous and both outputs must be 0 immediately while rst_n is low (combinational).
// Bits are consumed in aligned groups of 6 starting at the first clock edge after reset release.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 0;
    reg data = 0;
    wire m_ref, m_dut, n_ref, n_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(m_ref), .not_match(n_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(m_dut), .not_match(n_dut));

    integer errors = 0, samples = 0;
    reg skip = 0;
    task automatic check(input integer tag);
        begin
            if (!skip) begin
                samples = samples + 1;
                if ({m_ref, n_ref} !== {m_dut, n_dut}) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d {match,not_match} ref=%b%b dut=%b%b", $time, tag, m_ref, n_ref, m_dut, n_dut);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        skip = 0;
        #2.5 check(1);
        #2   check(2);
        #2   check(3);
        #2   check(4);
        #1   check(5);
    end

    // ------------------------------------------------------------------ stimulus primitives
    task automatic rst_low;
        begin
            rst_n = 0;
        end
    endtask

    // one clock cycle: wait posedge; +1 noise on data (+ reset action); +7 final data value (sampled at next posedge)
    // ract: 0 none, 1 assert@+1, 2 release@+1, 3 assert@+3, 4 assert@+6, 5 release@+6,
    //       6 glitch +2..+4, 7 glitch +6..+8, 8 glitch +3..+7
    task automatic step(input d, input integer ract);
        begin
            @(posedge clk); #1;
            data = $urandom;
            if (ract == 1) rst_low;
            if (ract == 2) rst_n = 1;
            #1;
            if (ract == 6) rst_low;
            #1;
            if (ract == 3 || ract == 8) rst_low;
            #1;
            if (ract == 6) rst_n = 1;
            #2;
            if (ract == 4 || ract == 7) rst_low;
            if (ract == 5) rst_n = 1;
            #1;
            data = d;
            if (ract == 8) rst_n = 1;
            #1;
            if (ract == 7) rst_n = 1;
        end
    endtask

    integer pend_rel = 0;                    // release action to be performed together with the next data bit
    task automatic send(input d);
        begin
            step(d, pend_rel);
            pend_rel = 0;
        end
    endtask

    // reset event styles: 0 assert@+1/hold1/release@+1, 1 assert@+3/release@+6, 2 assert@+6/release@+1,
    // 3..5 glitches (no clock edge), 6 assert@+1/hold3/release@+6.  d = data bit of the cycle in which the event starts.
    localparam NSTYLE = 7;
    task automatic rev(input integer style, input d);
        begin
            case (style)
                0: begin step(d, 1); pend_rel = 2; end
                1: begin step(d, 3); pend_rel = 5; end
                2: begin step(d, 4); pend_rel = 2; end
                3: step(d, 6);
                4: step(d, 7);
                5: step(d, 8);
                default: begin step(d, 1); step($urandom, 0); step($urandom, 0); pend_rel = 5; end
            endcase
        end
    endtask

    task automatic rnd(input integer n);
        integer k;
        begin for (k = 0; k < n; k = k + 1) send($urandom); end
    endtask
    task automatic bits(input [63:0] v, input integer n);   // MSB first
        integer k;
        begin for (k = n - 1; k >= 0; k = k - 1) send(v[k]); end
    endtask
    task automatic run(input v, input integer n);
        integer k;
        begin for (k = 0; k < n; k = k + 1) send(v); end
    endtask

    localparam [5:0] PAT = 6'b011100;

    integer i, j, k, s, r, g, rep;
    reg [5:0] w;
    initial begin
        // ---- initial reset (outputs must be 0 during reset), release together with the first bit of group 1
        step(0, 0); step(1, 0); step(0, 0);
        pend_rel = 2;
        bits(PAT, 6); bits(PAT, 6); rnd(6); bits(PAT, 6);
        // ---- every 6-bit group, many times, back to back (sequential, reversed, scrambled orders)
        for (rep = 0; rep < 8; rep = rep + 1) begin
            for (i = 0; i < 64; i = i + 1) begin
                if (rep == 0) g = i;
                else if (rep == 1) g = 63 - i;
                else g = (i * (4 * rep + 1) + 7 * rep) % 64;
                bits(g, 6);
            end
        end
        // ---- the matching group surrounded by every kind of neighbour group
        for (i = 0; i < 64; i = i + 1) begin
            bits(i, 6); bits(PAT, 6); bits(i, 6); bits(PAT, 6); bits(PAT, 6);
        end
        // ---- pattern at every alignment relative to the group boundary (reset restarts the grouping)
        for (s = 0; s < 6; s = s + 1) begin
            for (rep = 0; rep < 4; rep = rep + 1) begin
                rev(rep * 2, 0);
                rnd(s);
                bits(PAT, 6); bits(PAT, 6); bits(PAT, 6); rnd(6);
            end
        end
        // overlapping stream: 0111000111 00 ... (pattern repeated with shifts) must not give extra pulses
        bits(12'b0111_0001_1100, 12); bits(18'b011100_011100_011100, 18); rnd(8);
        bits(PAT, 6); run(0, 18); run(1, 18); run(0, 6); bits(PAT, 6); rnd(6);
        // ---- reset at every position in the group (k bits sent before the reset), every style
        for (s = 0; s < NSTYLE; s = s + 1) begin
            for (k = 0; k < 14; k = k + 1) begin
                // sometimes start with a mismatching group so that a non-restarting design diverges
                rnd($urandom_range(0, 1) * 6);
                if (k <= 6) bits(PAT >> (6 - k), k);
                else begin bits(PAT, 6); rnd(k - 6); end
                rev(s, (k < 6) ? PAT[5 - k] : $urandom);
                if (k < 6) bits(PAT, 5 - k);       // rest of the group as if nothing happened
                bits(PAT, 6); rnd(6); bits(PAT, 6); rnd(12);
            end
        end
        // reset exactly when a pulse is being shown (match / not_match), plus long resets with toggling data
        for (s = 0; s < NSTYLE; s = s + 1) begin
            bits(PAT, 6); rev(s, 0); bits(PAT, 6); rnd(6);
            bits(6'b111111, 6); rev(s, 1); bits(PAT, 6); rnd(6);
            bits(6'b011101, 6); rev(s, 1); bits(PAT, 6);
            bits(6'b100000, 6); rev(s, 1); rnd(5); bits(PAT, 6);
        end
        for (s = 0; s < 3; s = s + 1) begin
            rnd(s * 6 + 3);
            step(1, 1); for (i = 0; i < 9; i = i + 1) step($urandom, 0);
            pend_rel = 2; bits(PAT, 6); rnd(6);
        end
        // ---- random groups (matching 30%, one-bit error 30%, random 40%), random reset events
        for (i = 0; i < 4000; i = i + 1) begin
            r = $urandom_range(0, 99);
            if (r < 30) w = PAT;
            else if (r < 60) w = PAT ^ (6'd1 << $urandom_range(0, 5));
            else w = $urandom;
            bits(w, 6);
            if ($urandom_range(0, 9) == 0) begin
                // reset in the middle of the next group
                k = $urandom_range(0, 6);
                bits(PAT >> (6 - k), k);
                rev($urandom_range(0, NSTYLE - 1), $urandom);
            end
        end
        // ---- pure random with frequent resets, then pure random without
        for (i = 0; i < 6000; i = i + 1) begin
            send($urandom);
            if ($urandom_range(0, 24) == 0) rev($urandom_range(0, NSTYLE - 1), $urandom);
        end
        for (i = 0; i < 6000; i = i + 1) send($urandom);
        // ---- finish
        bits(PAT, 6); rnd(3);
        step(0, 1); step(0, 0); step(1, 2); step(0, 0); step(1, 0);
        @(posedge clk); #9.7;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
