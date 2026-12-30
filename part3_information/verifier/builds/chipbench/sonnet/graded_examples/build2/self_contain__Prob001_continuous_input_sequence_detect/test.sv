`timescale 1ns/1ps
// Testbench: inputs change after clock edges only (data gets a random "noise" value at +1ns and its final value at +7ns),
// reset is driven in many styles (sync-like, mid-cycle assert/release, glitches that touch no clock edge).
// Outputs compared at +2.5, +4.5, +6.5, +8.5, +9.5 ns after every posedge.
// Leniency: if the reference match is 1 when reset is asserted, comparisons are skipped until the next posedge
// (a design whose match register is only cleared on the next clock edge is accepted).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 0;
    reg a = 0;
    wire m_ref, m_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(m_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(m_dut));

    integer errors = 0, samples = 0;
    reg skip = 0;
    task automatic check(input integer tag);
        begin
            if (!skip) begin
                samples = samples + 1;
                if (m_ref !== m_dut) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d match ref=%b dut=%b", $time, tag, m_ref, m_dut);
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
            if (m_ref === 1'b1) skip = 1;     // lenient window: output may legally clear only at the next edge
        end
    endtask

    // one clock cycle: wait posedge; +1 noise on data (+ reset action); +7 final data value (sampled at next posedge)
    // ract: 0 none, 1 assert@+1, 2 release@+1, 3 assert@+3, 4 assert@+6, 5 release@+6,
    //       6 glitch +2..+4, 7 glitch +6..+8, 8 glitch +3..+7
    task automatic step(input d, input integer ract);
        begin
            @(posedge clk); #1;
            a = $urandom;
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
            a = d;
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

    localparam [7:0] PAT = 8'b0111_0001;

    integer i, j, k, s, r, len;
    reg [7:0] w;
    initial begin
        // ---- initial reset, then pattern immediately after release
        step(0, 0); step(1, 0); step(0, 0);
        pend_rel = 2;
        bits(PAT, 8); run(0, 12);
        // pattern, idle, pattern (zeros reset-value history is part of window)
        bits(PAT, 8); bits(PAT, 8); run(1, 3); run(0, 10);
        // ---- pattern with random prefix/suffix at all alignments
        for (i = 0; i < 300; i = i + 1) begin
            rnd($urandom_range(0, 12));
            bits(PAT, 8);
            rnd($urandom_range(0, 4));
        end
        // ---- overlapping occurrences (they share the last two bits "01" with the next "01")
        for (i = 0; i < 12; i = i + 1) begin
            rnd($urandom_range(0, 3));
            bits(PAT, 8);
            for (j = 0; j < 1 + (i % 4); j = j + 1) bits(PAT[5:0], 6);
            rnd($urandom_range(0, 3));
        end
        // ---- near misses: every single-bit error, then exact pattern straight after
        for (s = 0; s < 8; s = s + 1) begin
            for (r = 0; r < 4; r = r + 1) begin
                rnd($urandom_range(0, 9));
                w = PAT ^ (8'd1 << s);
                bits(w, 8);
                if (r[0]) bits(PAT, 8);
                rnd($urandom_range(0, 3));
            end
        end
        // ---- two-bit errors, shifted patterns, runs
        for (s = 0; s < 8; s = s + 1)
            for (j = 0; j < 8; j = j + 1) begin
                w = PAT ^ (8'd1 << s) ^ (8'd1 << j);
                bits(w, 8); rnd(2);
            end
        for (k = 1; k < 8; k = k + 1) begin   // truncated / rotated / extended pattern
            bits(PAT >> k, 8 - k); bits(PAT, 8);
            bits({PAT, PAT} >> k, 8); rnd(3);
        end
        run(0, 40); run(1, 40); run(0, 20); run(1, 20);
        for (i = 0; i < 40; i = i + 1) bits(2'b01, 2);
        for (i = 0; i < 40; i = i + 1) bits(2'b10, 2);
        run(0, 3); bits(PAT, 8);
        // ---- every pattern bit stream split by every reset style at every position (k = bits sent before reset)
        for (s = 0; s < NSTYLE; s = s + 1) begin
            for (k = 0; k < 12; k = k + 1) begin
                rnd($urandom_range(0, 4));
                if (k <= 8) bits(PAT >> (8 - k), k);
                else begin bits(PAT, 8); rnd(k - 8); end
                // reset event starts in the cycle that carries the next pattern bit
                rev(s, (k < 8) ? PAT[7 - k] : $urandom);
                if (k < 8) bits(PAT, 7 - k);   // rest of the pattern (bits k+1..7)
                rnd(12);
            end
        end
        // reset between the cycle in which a_tem completes and the cycle in which match would be seen, then pattern again
        for (s = 0; s < NSTYLE; s = s + 1) begin
            bits(PAT, 8); rev(s, 0); bits(PAT, 8); run(0, 4);
            bits(PAT, 8); rnd(1); rev(s, 0); rnd(3);
            bits(PAT, 8); run(0, 1); rev(s, 1); bits(PAT, 8); run(1, 2);
        end
        // ---- random streams assembled from pattern fragments, with random reset events
        for (i = 0; i < 4500; i = i + 1) begin
            r = $urandom_range(0, 99);
            if (r < 25) bits(PAT, 8);
            else if (r < 50) begin w = PAT ^ (8'd1 << $urandom_range(0, 7)); bits(w, 8); end
            else if (r < 62) begin len = $urandom_range(1, 7); bits(PAT >> (8 - len), len); end
            else if (r < 70) begin run($urandom, $urandom_range(1, 12)); end
            else rnd($urandom_range(1, 10));
            if ($urandom_range(0, 24) == 0) rev($urandom_range(0, NSTYLE - 1), $urandom);
        end
        // ---- pure random with frequent resets
        for (i = 0; i < 6000; i = i + 1) begin
            send($urandom);
            if ($urandom_range(0, 19) == 0) rev($urandom_range(0, NSTYLE - 1), $urandom);
        end
        // ---- finish with a clean run
        rnd(3); send(0); bits(PAT, 8); run(0, 6);
        step(0, 1); step(0, 0); step(1, 2); step(0, 0); step(1, 0);
        @(posedge clk); #9.7;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
