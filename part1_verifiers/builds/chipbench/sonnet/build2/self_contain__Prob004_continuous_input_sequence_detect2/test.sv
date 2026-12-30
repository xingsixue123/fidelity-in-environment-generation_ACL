// Testbench: "0110" detector on valid data (data_valid), Moore output, non-overlapping.
// Cycle based: clock period 10 (posedge at 5,15,...). Inputs change at P+3; samples at P+2 (after edge), P+6, P+8.
// Reset: the prompt does not say sync/async. Reset is only ever asserted for >= 1 full clock edge (no glitches that span no edge)
// -> sync and async resets behave identically; match must be 0 from the first edge that sees rst_n low on (and in the following
// cycles); in the cycle where rst_n falls the pre-edge samples are not compared (a synchronous design may still show match=1).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg data, data_valid;
    wire match_ref, match_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    integer errors = 0;
    integer samples = 0;
    integer n_match = 0;
    reg prev_rn = 1'b1;

    task chk;
        begin
            samples = samples + 1;
            if (match_ref !== match_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b match ref=%b dut=%b", $time, rst_n, data, data_valid, match_ref, match_dut);
            end
        end
    endtask

    // entered at P+3 of the previous edge; leaves at P'+3 of the next edge
    task cycle(input rn, input dv, input vld);
        begin
            rst_n = rn; data = dv; data_valid = vld;
            // in the cycle where rst_n falls, a synchronous-reset design may still show match=1 until the next edge: not compared
            #3 if (!(prev_rn === 1'b1 && rn === 1'b0)) chk;     // P+6
            #2 if (!(prev_rn === 1'b1 && rn === 1'b0)) chk;     // P+8
            prev_rn = rn;
            @(posedge clk);
            #2;                              // P'+2
            if (match_ref === 1'b1) n_match = n_match + 1;
            chk;
            #1;
        end
    endtask

    task v(input dv);  begin cycle(1'b1, dv, 1'b1); end endtask       // valid bit
    task iv(input dv); begin cycle(1'b1, dv, 1'b0); end endtask       // invalid cycle carrying dv
    task sendv(input [31:0] bits, input integer nb);                  // valid bits, MSB first
        integer q;
        begin for (q = nb - 1; q >= 0; q = q - 1) v(bits[q]); end
    endtask
    task do_reset(input integer len, input dv, input vld);
        integer q;
        begin for (q = 0; q < len; q = q + 1) cycle(1'b0, dv, vld); end
    endtask

    integer i, j, k;
    reg [31:0] rnd;

    initial begin
        rst_n = 1'b1; data = 1'b0; data_valid = 1'b0;
        #1 rst_n = 1'b0;
        @(posedge clk); #2; chk; #1;
        do_reset(2, 1'b1, 1'b1);
        // basics
        sendv(4'b0110, 4);  v(1); v(1); v(1);
        sendv(4'b0110, 4);  sendv(4'b0110, 4);              // back to back: two detections, none overlapping
        sendv(7'b0110110, 7); v(0); v(0);                   // 0110 110: second 0110 would share the last 0 -> must NOT match
        sendv(10'b0110_0110_11, 10);
        sendv(8'b00110110, 8);                              // 0 0110 110
        sendv(8'b01010110, 8);                              // restart after 010
        sendv(9'b0111_0110_0, 9);
        sendv(9'b1111_1011_0, 9);                           // 1 0110: first bit 1 must not matter
        // every position of an invalid cycle inside the pattern (invalid data must be ignored)
        for (i = 0; i <= 4; i = i + 1) begin
            for (j = 0; j < 2; j = j + 1) begin
                // send 0110 with an invalid cycle (carrying data j) inserted before bit i
                if (i == 0) iv(j);
                v(0); if (i == 1) iv(j);
                v(1); if (i == 2) iv(j);
                v(1); if (i == 3) iv(j);
                v(0); if (i == 4) iv(j);
                v(1); v(1); v(1);
            end
        end
        // invalid cycles with both data values, several in a row, in every state
        sendv(3'b011, 3); iv(1); iv(0); iv(0); v(0); v(1);   // 0110 detected despite invalid cycles
        sendv(2'b01, 2);  iv(0); iv(1); v(1); v(0); v(1);
        sendv(1'b0, 1);   iv(1); iv(1); iv(1); v(1); v(1); v(0); v(1);
        // accept state followed by an invalid cycle: restart from scratch (the last 0 is not reused)
        sendv(4'b0110, 4); iv(0); sendv(3'b110, 3); v(1);
        sendv(4'b0110, 4); iv(1); sendv(3'b110, 3); v(1);
        sendv(4'b0110, 4); iv(0); iv(0); sendv(3'b110, 3); v(1);
        // accept state followed by data 1 / data 0
        sendv(5'b0110_1, 5); sendv(2'b10, 2); v(1);
        sendv(5'b0110_0, 5); sendv(3'b110, 3); v(1);
        sendv(7'b0110_011, 7); v(0); v(1);
        // reset corners: reset in every state, with valid data present
        for (i = 0; i < 5; i = i + 1) begin
            sendv(4'b0110 >> (4 - i), i);          // prefix of the pattern: idle, 0, 01, 011, 0110
            do_reset(1, 1'b1, 1'b1);
            sendv(4'b0110, 4); v(1);
            sendv(4'b0110, 4);                       // second time without reset
            do_reset(1 + (i % 2), 1'b0, 1'b0);
            sendv(4'b0110, 4); v(1);
        end
        // reset while match is high (match must be 0 as soon as rst_n is low)
        for (i = 0; i < 4; i = i + 1) begin
            sendv(4'b0110, 4);
            do_reset(1 + i, i[0], i[1]);
            sendv(3'b110, 3); v(1);
        end
        // reset asserted with partial pattern, then the missing part after release must not match
        sendv(3'b011, 3); do_reset(1, 1'b0, 1'b1); v(0); v(1);
        sendv(2'b01, 2);  do_reset(2, 1'b1, 1'b1); sendv(2'b10, 2); v(1);
        // random: valid probability 25/50/75/100%, data biased
        for (k = 0; k < 30000; k = k + 1) begin
            rnd = $urandom;
            case (k / 6000)
                0: cycle(1'b1, rnd[0], rnd[1] | rnd[2] | rnd[3]);
                1: cycle(1'b1, rnd[0], rnd[1]);
                2: cycle(1'b1, rnd[0] | rnd[4], rnd[1] & rnd[2]);
                3: cycle(1'b1, rnd[0] ^ rnd[5] ^ rnd[6], 1'b1);
                default: cycle(1'b1, rnd[0], rnd[1] | rnd[2]);
            endcase
            if (rnd[24:15] == 10'd0) do_reset(1 + rnd[12:11], rnd[13], rnd[14]);
        end
        // random with injected patterns, invalid sprinkles and resets
        for (k = 0; k < 6000; k = k + 1) begin
            rnd = $urandom;
            case (rnd[3:0])
                4'd0, 4'd1, 4'd2: sendv(4'b0110, 4);
                4'd3: begin sendv(3'b011, 3); iv(rnd[8]); if (rnd[9]) iv(rnd[10]); v(0); end
                4'd4: begin sendv(4'b0110, 4); iv(rnd[8]); sendv(3'b110, 3); end
                4'd5: begin sendv(4'b0110, 4); sendv(3'b110, 3); v(rnd[8]); end
                4'd6: begin sendv(rnd[2:0] + 3'd0, 1 + rnd[11:9] % 3); do_reset(1 + rnd[12], rnd[13], rnd[14]); end
                4'd7: begin sendv(4'b0110, 4); do_reset(1, rnd[13], rnd[14]); end
                4'd8: begin sendv(4'b0110 ^ (4'h1 << rnd[9:8]), 4); end
                default: begin sendv(rnd[15:8], 1 + rnd[18:16]); iv(rnd[19]); end
            endcase
        end
        v(1); v(1); v(1);
        #1 $display("Hint: reference produced %0d match cycles", n_match);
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
