`timescale 1ns/1ps
// Testbench: input data changes after clock edges only (random "noise" at +1ns, final value at +7ns).
// flag is compared at +2.5, +4.5, +6.5, +8.5, +9.5 after every posedge.
// The prompt pins down an asynchronous active-low reset (flag must read 0 whenever rst is low), so no leniency: reset is
// asserted/released at many points inside the clock period (+1, +3, +6 ns) and as short glitches that touch no clock edge,
// and flag is compared while rst is low.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst = 0;
    reg data = 0;
    wire f_ref, f_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(f_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(f_dut));

    integer errors = 0, samples = 0;
    reg skip = 0;
    task automatic check(input integer tag);
        begin
            if (!skip) begin
                samples = samples + 1;
                if (f_ref !== f_dut) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d flag ref=%b dut=%b", $time, tag, f_ref, f_dut);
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
            rst = 0;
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
            if (ract == 2) rst = 1;
            #1;
            if (ract == 6) rst_low;
            #1;
            if (ract == 3 || ract == 8) rst_low;
            #1;
            if (ract == 6) rst = 1;
            #2;
            if (ract == 4 || ract == 7) rst_low;
            if (ract == 5) rst = 1;
            #1;
            data = d;
            if (ract == 8) rst = 1;
            #1;
            if (ract == 7) rst = 1;
        end
    endtask

    integer pend_rel = 0;                    // release to be performed together with the next data bit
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
        integer q;
        begin for (q = 0; q < n; q = q + 1) send($urandom); end
    endtask
    task automatic bits(input [63:0] v, input integer n);   // MSB first
        integer q;
        begin for (q = n - 1; q >= 0; q = q - 1) send(v[q]); end
    endtask
    task automatic run(input v, input integer n);
        integer q;
        begin for (q = 0; q < n; q = q + 1) send(v); end
    endtask

    // drive the FSM into state k (0..4) from S0: data 1 advances, zeros are held (extra zeros sprinkled in)
    task automatic goto(input integer k, input integer zeros);
        integer q;
        begin
            for (q = 0; q < k; q = q + 1) begin
                send(1);
                if (zeros > 0 && q < 3) run(0, zeros);
            end
        end
    endtask

    integer i, j, k, s, r, rep, len, p;
    initial begin
        // ---- initial reset (flag must be 0), release together with the first bit; walk through all states
        step(0, 0); step(1, 0); step(0, 0);
        pend_rel = 2;
        run(0, 3);
        run(1, 4); run(1, 1); run(0, 1); run(1, 5); run(0, 5);
        run(1, 3); run(0, 2); run(1, 1); run(0, 1); run(0, 1); run(1, 4); run(0, 1); run(1, 4); run(1, 4); run(0, 4);
        // ---- every (state, data) pair, reached with and without hold cycles
        for (k = 0; k < 5; k = k + 1)
            for (j = 0; j < 4; j = j + 1)
                for (i = 0; i < 2; i = i + 1) begin
                    rev(0, 0);
                    goto(k, j);
                    send(i);              // input in state k
                    send(i); send(1 - i); send(1); send(1); run(0, 2);
                end
        // ---- all 10-bit words from the reset state
        for (i = 0; i < 1024; i = i + 1) begin
            rev(0, 0);
            bits(i, 10);
            run(0, 2);
        end
        // ---- all 8-bit words back to back without reset
        for (i = 0; i < 256; i = i + 1) bits(i, 8);
        for (i = 255; i >= 0; i = i - 1) begin bits(i, 8); send(i[0]); end
        // ---- reset in every state (and with data pending in the cycle), every style, then continue with ones
        for (s = 0; s < NSTYLE; s = s + 1)
            for (k = 0; k < 5; k = k + 1)
                for (j = 0; j < 3; j = j + 1) begin
                    goto(k, j);
                    rev(s, j[0]);
                    run(1, 6); run(0, 2);        // after reset the machine restarts in S0: flag only after 4 ones
                    goto(k, 0); run(0, 1); run(1, 5);
                end
        // flag high (state S4) when the reset arrives, in all styles and at all offsets inside the clock period
        for (s = 0; s < NSTYLE; s = s + 1)
            for (rep = 0; rep < 6; rep = rep + 1) begin
                run(1, 4 + (rep % 2)); if (rep >= 4) run(0, 1);
                rev(s, rep[0]);
                run(1, 5); run(0, 2);
            end
        // very long and very short resets with toggling data
        for (s = 0; s < 4; s = s + 1) begin
            run(1, 3);
            step(1, 1); for (i = 0; i < 5 + s * 7; i = i + 1) step($urandom, 0);
            pend_rel = 2; run(1, 5); run(0, 3);
        end
        // ---- runs of ones / zeros / alternating
        run(0, 40); run(1, 40); run(0, 20); run(1, 20);
        for (i = 0; i < 40; i = i + 1) bits(2'b10, 2);
        for (i = 0; i < 40; i = i + 1) bits(3'b110, 3);
        for (i = 0; i < 40; i = i + 1) bits(4'b1110, 4);
        // ---- random biased streams with random reset events
        for (rep = 0; rep < 6; rep = rep + 1) begin
            case (rep) 0: p = 50; 1: p = 80; 2: p = 20; 3: p = 65; 4: p = 90; default: p = 35; endcase
            for (i = 0; i < 3000; i = i + 1) begin
                send($urandom_range(0, 99) < p);
                if ($urandom_range(0, 49) == 0) rev($urandom_range(0, NSTYLE - 1), $urandom);
            end
        end
        // ---- pure random with frequent resets, then pure random without
        for (i = 0; i < 6000; i = i + 1) begin
            send($urandom);
            if ($urandom_range(0, 14) == 0) rev($urandom_range(0, NSTYLE - 1), $urandom);
        end
        for (i = 0; i < 6000; i = i + 1) send($urandom);
        // ---- finish
        run(1, 5); run(0, 3);
        step(0, 1); step(0, 0); step(1, 2); step(0, 0); step(1, 0);
        @(posedge clk); #9.7;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
