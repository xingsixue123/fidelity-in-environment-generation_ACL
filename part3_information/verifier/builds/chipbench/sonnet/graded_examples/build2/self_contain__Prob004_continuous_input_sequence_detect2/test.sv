`timescale 1ns/1ps
// Testbench: inputs (data, data_valid) change after clock edges only (random "noise" at +1ns, final value at +7ns),
// so a match that depends combinationally on the current inputs is caught. match is compared at +2.5, +4.5, +6.5, +8.5, +9.5
// after every posedge.
// The prompt does not say whether the reset is sampled synchronously or asynchronously, so reset is only changed right after
// a clock edge and always held across >= 1 clock edge (no glitches); if match==1 when reset is asserted, comparisons are
// skipped until the next clock edge (sync designs clear the state then; async or gated ones clear it earlier).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 0;
    reg data = 0, data_valid = 0;
    wire m_ref, m_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(m_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(m_dut));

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
            if (m_ref === 1'b1) skip = 1;     // lenient window
        end
    endtask

    // one clock cycle: wait posedge; +1 noise on the inputs (+ reset action); +7 final input values (sampled at next posedge)
    // ract: 0 none, 1 assert@+1, 2 release@+1
    task automatic step(input d, input v, input integer ract);
        begin
            @(posedge clk); #1;
            data = $urandom; data_valid = $urandom;
            if (ract == 1) rst_low;
            if (ract == 2) rst_n = 1;
            #6;
            data = d; data_valid = v;
            #1;
        end
    endtask

    integer pend_rel = 0;                    // release to be performed together with the next input
    task automatic send(input d, input v);
        begin
            step(d, v, pend_rel);
            pend_rel = 0;
        end
    endtask

    // reset event: assert at +1 of the cycle carrying (d,v), hold for 1 + extra clock edges, release with the next input
    task automatic rev(input integer extra, input d, input v);
        integer q;
        begin
            step(d, v, 1);
            for (q = 0; q < extra; q = q + 1) step($urandom, $urandom, 0);
            pend_rel = 2;
        end
    endtask

    task automatic vb(input d);  send(d, 1'b1); endtask
    task automatic gap(input integer n);          // n invalid cycles with random data
        integer q;
        begin for (q = 0; q < n; q = q + 1) send($urandom, 1'b0); end
    endtask
    task automatic vrnd(input integer n);        // n valid random bits
        integer q;
        begin for (q = 0; q < n; q = q + 1) vb($urandom); end
    endtask
    task automatic bits(input [63:0] val, input integer n);   // n valid bits, MSB first
        integer q;
        begin for (q = n - 1; q >= 0; q = q - 1) vb(val[q]); end
    endtask
    task automatic vrun(input d, input integer n);
        integer q;
        begin for (q = 0; q < n; q = q + 1) vb(d); end
    endtask
    // 4 pattern bits with gap slots: gaps[i] invalid cycles (garbage data given by gd bits) before pattern bit i (i=0..3)
    // and gl invalid cycles after the last bit (the cycle(s) in which match is high)
    task automatic gpat(input [3:0] pat, input integer g0, input integer g1, input integer g2, input integer g3,
                        input integer gl, input [7:0] gd);
        integer q;
        begin
            for (q = 0; q < g0; q = q + 1) send(gd[q], 1'b0);
            vb(pat[3]);
            for (q = 0; q < g1; q = q + 1) send(gd[q+1], 1'b0);
            vb(pat[2]);
            for (q = 0; q < g2; q = q + 1) send(gd[q+2], 1'b0);
            vb(pat[1]);
            for (q = 0; q < g3; q = q + 1) send(gd[q+3], 1'b0);
            vb(pat[0]);
            for (q = 0; q < gl; q = q + 1) send(gd[q+4], 1'b0);
        end
    endtask

    localparam [3:0] PAT = 4'b0110;

    integer i, j, k, s, r, g, rep, n;
    reg [3:0] w;
    initial begin
        // ---- initial reset, release together with the first input
        step(0, 0, 0); step(1, 1, 0); step(0, 1, 0);
        pend_rel = 2;
        bits(PAT, 4); vrnd(3);
        // back-to-back detections: 0110 0110 0110, overlapping look-alike 0110110 (no 2nd detection), 01100110
        bits(PAT, 4); bits(PAT, 4); bits(PAT, 4); vrun(1, 3);
        bits(7'b0110110, 7); vrun(1, 3);
        bits(8'b0110_0110, 8); vrun(0, 3);
        bits(10'b0110_0_0110_0, 10); bits(PAT, 4); vrun(1, 2); vrun(0, 2);
        bits(PAT, 4); vb(1); bits(PAT, 4); vb(0); vb(0); bits(PAT, 4); vrnd(4);
        // ---- all 4-bit words (valid always high) with random prefix, followed by the pattern
        for (i = 0; i < 16; i = i + 1) begin
            for (rep = 0; rep < 4; rep = rep + 1) begin
                vrnd($urandom_range(0, 5)); bits(i, 4); if (rep[0]) bits(PAT, 4); vrnd($urandom_range(0, 3));
            end
        end
        // ---- pattern at all alignments
        for (i = 0; i < 300; i = i + 1) begin
            vrnd($urandom_range(0, 8)); bits(PAT, 4); vrnd($urandom_range(0, 3));
        end
        // ---- runs
        vrun(0, 40); vrun(1, 40); vrun(0, 20); bits(PAT, 4); vrun(1, 20);
        for (i = 0; i < 40; i = i + 1) bits(2'b01, 2);
        for (i = 0; i < 40; i = i + 1) bits(3'b011, 3);
        // ---- pattern with invalid cycles (garbage data) at every slot, all gap lengths, all garbage values
        for (g = 0; g < 5; g = g + 1)
            for (n = 1; n < 4; n = n + 1)
                for (k = 0; k < 8; k = k + 1) begin
                    vrnd($urandom_range(0, 2));
                    gpat(PAT, (g == 0) ? n : 0, (g == 1) ? n : 0, (g == 2) ? n : 0, (g == 3) ? n : 0, (g == 4) ? n : 0,
                         {5'b0, k[2:0]} ^ ($urandom & 8'hF8));
                    // what follows: "110" (must NOT detect after a restart), "0110" (must detect), random
                    case (k % 4)
                        0: bits(3'b110, 3);
                        1: bits(PAT, 4);
                        2: begin vb(0); gap(1); bits(3'b110, 3); end
                        default: vrnd(3);
                    endcase
                    vrnd(2);
                end
        // ---- near-miss patterns with garbage invalid cycles; every position of a gap inside every 4-bit word
        for (i = 0; i < 16; i = i + 1)
            for (g = 0; g < 5; g = g + 1) begin
                w = i;
                vrnd($urandom_range(0, 2));
                gpat(w, (g == 0) ? 1 : 0, (g == 1) ? 1 : 0, (g == 2) ? 1 : 0, (g == 3) ? 1 : 0, (g == 4) ? 1 : 0, $urandom);
                vb(1); vb(1); vb(0); vrnd(2);
            end
        // ---- ACC cycle: valid low (restart) / valid high with 0 (new first 0) / valid high with 1
        for (rep = 0; rep < 8; rep = rep + 1) begin
            bits(PAT, 4); send(rep[0], 1'b0); send(rep[1], rep[2]); bits(3'b110, 3); vrnd(2);
            bits(PAT, 4); send(0, 1'b0); bits(PAT, 4); vrnd(2);
            bits(PAT, 4); send(0, 1'b1); bits(3'b110, 3); vrnd(2);
            bits(PAT, 4); send(1, 1'b0); send(0, 1'b0); bits(PAT, 4); vrnd(2);
            bits(PAT, 4); gap(2); vb(0); vb(1); vb(1); vb(0); vrnd(2);
            bits(3'b011, 3); gap(rep % 4); vb(0); gap(1); vb(1); vrnd(1);
        end
        // ---- reset in the middle of the pattern (k bits sent before the reset; all hold lengths)
        for (s = 0; s < 2; s = s + 1) begin
            for (rep = 0; rep < 2; rep = rep + 1)
                for (k = 0; k < 7; k = k + 1) begin
                    vrnd($urandom_range(0, 3));
                    if (k <= 4) bits(PAT >> (4 - k), k);
                    else begin bits(PAT, 4); gap(k - 4); end
                    if (rep == 0) rev(s * 3, (k < 4) ? PAT[3 - k] : $urandom, 1'b1);
                    else          rev(s * 3, $urandom, $urandom);
                    if (k < 4) bits(PAT, 3 - k);         // rest of the pattern as if nothing happened
                    vrnd(4); bits(PAT, 4); vrnd(3);
                end
            // reset while the accept state is shown, with invalid data / valid data in that cycle
            for (k = 0; k < 6; k = k + 1) begin
                bits(PAT, 4); rev(s * 2, k[0], k[1]); bits(PAT, 4); vrnd(2);
                bits(PAT, 4); gap(1); rev(s, 1, 1); bits(3'b110, 3); vrnd(2);
            end
        end
        // ---- random streams: valid probability 100/90/50/20 %, planted patterns with random gaps, random resets
        for (rep = 0; rep < 4; rep = rep + 1) begin
            case (rep) 0: n = 100; 1: n = 90; 2: n = 50; default: n = 20; endcase
            for (i = 0; i < 5000; i = i + 1) begin
                r = $urandom_range(0, 99);
                if (r < 25) begin
                    // pattern with random gaps (garbage data)
                    gpat(PAT, ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0),
                         ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0), $urandom);
                end else if (r < 45) begin
                    w = PAT ^ (4'd1 << $urandom_range(0, 3));
                    gpat(w, ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0),
                         ($urandom_range(0, 9) == 0), ($urandom_range(0, 9) == 0), $urandom);
                end else begin
                    send($urandom, ($urandom_range(0, 99) < n));
                end
                if ($urandom_range(0, 59) == 0) rev($urandom_range(0, 3), $urandom, $urandom);
            end
        end
        // ---- pure random
        for (i = 0; i < 6000; i = i + 1) begin
            send($urandom, $urandom);
            if ($urandom_range(0, 24) == 0) rev($urandom_range(0, 2), $urandom, $urandom);
        end
        // ---- finish
        bits(PAT, 4); vrnd(3);
        step(0, 0, 1); step(0, 0, 0); step(1, 1, 2); step(0, 0, 0); step(1, 1, 0);
        @(posedge clk); #9.7;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
