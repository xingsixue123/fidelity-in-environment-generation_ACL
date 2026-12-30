// Testbench: non-overlapping "011100" detector working on groups of six bits (Moore outputs match / not_match).
// Cycle based: clock period 10 (posedge at 5,15,...). Inputs change at P+3; samples at P+2 (after edge), P+6 and P+8.
// Reset is asynchronous by the prompt: rst_n is dropped mid-cycle (held, or as a short glitch that spans no clock edge)
// and the outputs are compared at P+6 (and P+8) of that cycle. Outputs depend on the state only, so P+6/P+8 samples
// (taken after the new data bit is applied) also catch Mealy-style designs.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg data;
    wire match_ref, not_match_ref, match_dut, not_match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    integer errors = 0;
    integer samples = 0;
    integer n_match = 0, n_notmatch = 0;

    task chk;
        begin
            samples = samples + 1;
            if ({match_ref, not_match_ref} !== {match_dut, not_match_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b data=%b ref(match,not_match)=%b%b dut=%b%b", $time, rst_n, data,
                             match_ref, not_match_ref, match_dut, not_match_dut);
            end
        end
    endtask

    // rmode: 0 = rst_n high, 1 = rst_n low from P+3 (held), 2 = low glitch P+3..P+7 (no clock edge)
    task cycle(input integer rmode, input dv);
        begin
            data = dv;
            case (rmode)
                0: rst_n = 1'b1;
                default: rst_n = 1'b0;
            endcase
            #3 chk;                          // P+6
            if (rmode == 2) begin
                #1 rst_n = 1'b1;             // P+7
                #1 chk;                      // P+8
            end else begin
                #2 chk;                      // P+8
            end
            @(posedge clk);
            #2;                              // P'+2
            if (match_ref === 1'b1) n_match = n_match + 1;
            if (not_match_ref === 1'b1) n_notmatch = n_notmatch + 1;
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

    task do_reset(input integer len, input dv);
        integer q;
        begin
            for (q = 0; q < len; q = q + 1) cycle(1, dv);
        end
    endtask

    integer i, j, k, r;
    reg [31:0] rnd;
    reg [5:0] g;

    initial begin
        rst_n = 1'b1; data = 1'b0;
        #1 rst_n = 1'b0;
        @(posedge clk); #2; chk; #1;
        do_reset(2, 1'b1);
        // each of the 64 possible groups, isolated by one matching group, then all 64 in sequence
        for (i = 0; i < 64; i = i + 1) begin
            send(6'b011100, 6);
            send(i[5:0], 6);
        end
        for (i = 0; i < 64; i = i + 1) send(i[5:0], 6);
        // pattern repeated, shifted by 1..5 positions inside the stream (group alignment matters)
        for (j = 1; j < 6; j = j + 1) begin
            do_reset(1, 1'b0);
            send(32'h0, j);
            for (i = 0; i < 5; i = i + 1) send(6'b011100, 6);
            send(32'hFFFFFFFF, 6);
        end
        // first bit wrong, rest of pattern right => skip whole group, next group checked from the 7th bit
        do_reset(1, 1'b0);
        send({6'b111100, 6'b011100, 6'b011100}, 18);
        send({6'b001110, 6'b011100}, 12);
        // divergences at every position, followed by a good group
        for (i = 0; i < 6; i = i + 1) begin
            send(6'b011100 ^ (6'h1 << i), 6);
            send(6'b011100, 6);
        end
        // reset in the middle of a group at each position (held reset, data continues), then a good group starts afresh
        for (i = 0; i < 6; i = i + 1) begin
            send(6'b011100, i);                 // first i bits of the pattern (prefix)
            do_reset(1, 1'b1);
            send(6'b011100, 6);
            send(6'b011100, 6);
        end
        // reset glitch (no clock edge) at each position of a group
        for (i = 0; i < 6; i = i + 1) begin
            send(6'b011100, i);
            cycle(2, 1'b1);
            send(6'b011100, 6);
            send(6'b011100, 6);
            send(6'b000000, 6);
        end
        // reset while a match / not_match pulse is high (async: outputs drop at once)
        for (i = 0; i < 4; i = i + 1) begin
            send(6'b011100, 6);                 // pulse high now
            if (i[0]) cycle(2, 1'b0); else cycle(1, 1'b0);
            do_reset(i[1] ? 2 : 0, 1'b0);
            send(6'b011100, 6);
            send(6'b111111, 6);                 // not_match pulse high now
            if (i[0]) cycle(1, 1'b1); else cycle(2, 1'b1);
            send(6'b011100, 6);
        end
        // long reset with toggling data
        for (i = 0; i < 12; i = i + 1) cycle(1, i[0]);
        send(6'b011100, 6);
        // random groups with a high share of matches and near misses
        for (k = 0; k < 6000; k = k + 1) begin
            rnd = $urandom;
            case (rnd[3:0])
                4'd0, 4'd1, 4'd2: send(6'b011100, 6);
                4'd3, 4'd4: send(6'b011100 ^ (6'h1 << (rnd[8:6] % 6)), 6);
                4'd5: send(rnd[15:10], 6);
                4'd6: send(rnd[15:10], rnd[18:16] % 6);          // partial group (shifts alignment)
                4'd7: do_reset(1 + rnd[5:4], rnd[8]);
                4'd8: cycle(2, rnd[9]);
                4'd9: begin send(6'b011100, 6); cycle(rnd[5] ? 2 : 1, rnd[9]); end
                4'd10: begin send(6'b011100, 3 + rnd[6:4] % 3); cycle(rnd[5] ? 2 : 1, rnd[9]); end
                default: send(rnd[15:10], 6);
            endcase
        end
        // pure random bits, rare resets
        for (k = 0; k < 20000; k = k + 1) cycle((($urandom % 1500) == 0) ? 1 + ($urandom % 2) : 0, ($urandom % 2) != 0);
        send(32'h0, 7);
        #1 $display("Hint: reference produced %0d match and %0d not_match cycles", n_match, n_notmatch);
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
