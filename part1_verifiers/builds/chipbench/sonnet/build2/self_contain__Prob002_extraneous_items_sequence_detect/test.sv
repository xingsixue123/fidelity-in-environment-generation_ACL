// Testbench: "011XXX110" detector, match = front_ok & back_ok (2 cycles latency), ASYNC active-low reset (stated in the prompt).
// Cycle based: clock period 10 (posedge at 5,15,...). Inputs change at P+3; samples at P+2 (after the edge), P+6 and P+8.
// Reset modes: 0 = rst_n high, 1 = rst_n driven low at P+3 (mid-cycle, held), 2 = short low glitch P+3..P+7 that spans no clock edge.
// Because the prompt demands asynchronous reset, outputs are compared 3 units after rst_n falls (P+6) as well.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg a;
    wire match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    integer errors = 0;
    integer samples = 0;
    integer ref_matches = 0;

    task chk;
        begin
            samples = samples + 1;
            if (match_ref !== match_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b a=%b match ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
            end
        end
    endtask

    // entered at P+3 of the previous edge; leaves at P'+3 of the next edge
    task cycle(input integer rmode, input av);
        begin
            a = av;
            case (rmode)
                0: rst_n = 1'b1;
                1: rst_n = 1'b0;
                default: rst_n = 1'b0;      // glitch
            endcase
            #3 chk;                          // P+6  (async reset must have acted; also settles `<= #1` style designs)
            if (rmode == 2) begin
                #1 rst_n = 1'b1;             // P+7  (glitch ends, no clock edge seen)
                #1 chk;                      // P+8
            end else begin
                #2 chk;                      // P+8
            end
            @(posedge clk);
            #2;                              // P'+2
            if (match_ref === 1'b1) ref_matches = ref_matches + 1;
            chk;
            #1;
        end
    endtask

    task send(input [31:0] bits, input integer nb);   // MSB first
        integer q;
        begin
            for (q = nb - 1; q >= 0; q = q - 1) cycle(0, bits[q]);
        end
    endtask

    task do_reset(input integer len, input av);       // held reset, spans len edges
        integer q;
        begin
            for (q = 0; q < len; q = q + 1) cycle(1, av);
        end
    endtask

    integer i, k, r;
    reg [8:0] pat9;
    reg [31:0] rnd;

    initial begin
        rst_n = 1'b1; a = 1'b0;
        #1 rst_n = 1'b0;
        @(posedge clk); #2; chk; #1;          // first edge with reset low
        do_reset(2, 1'b1);
        send(32'h0, 10);
        // all 8 middle values, isolated
        for (i = 0; i < 8; i = i + 1) begin
            pat9 = {3'b011, i[2:0], 3'b110};
            send(pat9, 9);
            send(32'h0, 4);
        end
        // all 8 middle values, back to back (overlap of pattern windows impossible, but flags overlap)
        for (i = 0; i < 8; i = i + 1) begin
            pat9 = {3'b011, i[2:0], 3'b110};
            send(pat9, 9);
        end
        send(32'h0, 4);
        // overlapping windows: the tail "110" of one match can be the head of... (011 011 110 / 011110110 etc.)
        send(32'b011_011_110_110_110, 15);
        send(32'b0110_1111_0, 9);
        send(32'b011_110_110_011_110, 15);
        send(32'h0, 4);
        // near misses: flip each single bit of the fixed 6 bits (must not match), flip middle bits (must match)
        for (i = 0; i < 9; i = i + 1) begin
            send(32'hF0F0F0F0, 3);
            send({3'b011, 3'b101, 3'b110} ^ (9'h1 << i), 9);
            send(32'h0, 3);
        end
        // a 8-bit and 10-bit window must not alias: patterns shifted
        send(32'b011_000_11, 8);  send(32'b0, 3);
        send(32'b1_011_000_110, 10); send(32'b1, 1); send(32'b0, 4);
        // reset corners ---------------------------------------------------------------
        // (a) reset mid-pattern: first half, reset, second half -> no match
        send(32'b011_101, 6);
        do_reset(1, 1'b1);
        send(32'b110, 3);
        send(32'h0, 4);
        // (b) async reset asserted while match is 1 (match must drop at once, checked at P+6), then pattern again
        send({3'b011, 3'b111, 3'b110}, 9);   // last bit sampled at e0; after the next edge match=1
        cycle(0, 1'b0);                       // edge e1 happens here -> match high in next window
        cycle(1, 1'b0);                       // reset asserted mid-cycle while match is high: compare at P+4
        cycle(0, 1'b0);
        send(32'h0, 3);
        // (c) same with a longer reset
        send({3'b011, 3'b010, 3'b110}, 9);
        cycle(0, 1'b1);
        do_reset(3, 1'b1);
        send(32'h0, 3);
        // (d) glitch reset (no clock edge inside) in the middle of a pattern: state must be cleared
        send(32'b011_101, 6);
        cycle(2, 1'b1);                       // glitch with a=1
        send(32'b10, 2);                      // would complete 011 101 1 10 -> no, only if state kept
        send(32'b0, 4);
        send(32'b011_000_11, 8);
        cycle(2, 1'b0);
        send(32'b0, 1);                       // would complete the pattern if not cleared
        send(32'b0, 4);
        // glitch while match is pending/high
        send({3'b011, 3'b001, 3'b110}, 9);
        cycle(0, 1'b0);
        cycle(2, 1'b0);
        send(32'h0, 4);
        send({3'b011, 3'b001, 3'b110}, 9);
        cycle(2, 1'b1);
        send(32'h0, 4);
        // reset exactly when the front flag is set but back flag not yet
        send(32'b011_000_1, 7);
        cycle(2, 1'b1);
        send(32'b110, 3);
        send(32'h0, 4);
        // random streams with injected patterns and random resets (held, glitch)
        for (k = 0; k < 5000; k = k + 1) begin
            rnd = $urandom;
            case (rnd[3:0])
                4'd0, 4'd1, 4'd2: begin pat9 = {3'b011, rnd[10:8], 3'b110}; send(pat9, 9); end
                4'd3: begin pat9 = {3'b011, rnd[10:8], 3'b110} ^ (9'h1 << (rnd[15:12] % 9)); send(pat9, 9); end
                4'd4: do_reset(1 + rnd[5:4], rnd[8]);
                4'd5: begin cycle(2, rnd[9]); end
                4'd6: begin send({3'b011, rnd[10:8], 3'b110}, 9); cycle(0, rnd[9]); cycle(1 + (rnd[6] ? 1 : 0), rnd[10]); end
                4'd7: begin send({3'b011, rnd[10:8], 3'b11}, 8); cycle(rnd[5] ? 2 : 0, rnd[9]); cycle(0, 1'b0); end
                default: begin
                    for (r = 0; r < 1 + rnd[6:4]; r = r + 1) cycle(0, $urandom);
                end
            endcase
        end
        for (k = 0; k < 20000; k = k + 1) cycle(0, ($urandom % 2 != 0));
        send(32'h0, 4);
        #1 $display("Hint: reference produced %0d match cycles", ref_matches);
        $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
