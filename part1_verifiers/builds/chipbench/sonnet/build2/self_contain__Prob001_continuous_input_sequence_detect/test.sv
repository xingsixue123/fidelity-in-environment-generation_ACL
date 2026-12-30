// Testbench: 8-bit continuous sequence detector (pattern 0111_0001, first bit sent = MSB = 0).
// Cycle based: clock period 10 (posedge at 5,15,...). Inputs change at P+3; samples at P+2 (after edge) and P+8 (before next edge).
// The prompt says "negative edge active reset" without naming sync/async: both are accepted -> the comparison is masked
// in the cycle in which rst_n is asserted mid-cycle, and reset is only ever asserted for >= 1 full clock edge.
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
    reg rst_prev = 1'b0;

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
    task cycle(input rn, input av);
        begin
            rst_n = rn;
            a = av;
            #5;                               // P+8
            if (!(rst_prev && !rn)) chk;      // sample B (masked when reset was asserted mid-cycle)
            rst_prev = rn;
            @(posedge clk);
            #2;                               // P'+2
            if (match_ref === 1'b1) ref_matches = ref_matches + 1;
            chk;                              // sample A
            #1;
        end
    endtask

    task send(input [31:0] bits, input integer nb);   // MSB first
        integer q;
        begin
            for (q = nb - 1; q >= 0; q = q - 1) cycle(1'b1, bits[q]);
        end
    endtask

    task do_reset(input integer len, input av);
        integer q;
        begin
            for (q = 0; q < len; q = q + 1) cycle(1'b0, av);
        end
    endtask

    integer i, k, r;
    reg [7:0] pat = 8'b0111_0001;
    reg [31:0] rnd;

    initial begin
        rst_n = 1'b1; a = 1'b0;
        #1 rst_n = 1'b0;
        @(posedge clk); #2; chk; #1;           // first edge with reset low (state defined from here on)
        rst_prev = 1'b0;
        do_reset(2, 1'b1);
        // idle zeros, then the pattern, repeated, with gaps
        send(32'h0, 10);
        send(pat, 8);
        send(32'h0, 3);
        send({pat, pat}, 16);                  // back-to-back patterns
        send(32'hFFFFFFFF, 9);
        send(pat, 8);
        // near misses: flip every bit position of the pattern once
        for (i = 0; i < 8; i = i + 1) begin
            send(32'hA5A5A5A5, 5);
            send(pat ^ (8'h1 << i), 8);
            send(32'h0, 2);
        end
        // pattern with different prefixes / suffix overlaps (0111_0001 does not self overlap on 1 bit: tail 1 head 0)
        send(32'b0111_0001_0111_0001_0111_0000_0111_0001, 32);
        send(32'b1_0111_0001_1_0111_0001, 18);
        // reset corner: pattern split by reset.
        send(32'b0111, 4);
        do_reset(1, 1'b0);
        send(32'b0001, 4);                      // 0111 | reset | 0001 -> must NOT match (register cleared)
        send(32'h0, 4);
        // after reset the cleared register supplies the leading 0: 111_0001 alone must match
        do_reset(2, 1'b1);
        send(32'b111_0001, 7);
        send(32'h0, 2);
        do_reset(1, 1'b0);
        send(32'b1110001, 7);
        send(32'h0, 3);
        // reset in the cycle right after the completing bit (match pending) and during match
        send(pat, 8);
        do_reset(1, 1'b1);                      // match must not appear / must be cleared
        send(32'h0, 3);
        send(pat, 8);
        send(32'h1, 1);
        do_reset(3, 1'b1);
        send(pat, 8);
        send(pat, 7);
        do_reset(1, 1'b0);
        send(32'h0, 3);
        // random streams with injected patterns and random resets
        for (k = 0; k < 6000; k = k + 1) begin
            rnd = $urandom;
            case (rnd[3:0])
                4'd0, 4'd1: send(pat, 8);
                4'd2: send(pat ^ (8'h1 << rnd[6:4]), 8);
                4'd3: send({pat[6:0], 1'b0} | rnd[7], 8);
                4'd4: begin do_reset(1 + rnd[5:4], rnd[8]); end
                4'd5: send(pat, 4 + rnd[6:4]);
                default: begin
                    for (r = 0; r < 1 + rnd[6:4]; r = r + 1) cycle(1'b1, $urandom);
                end
            endcase
        end
        for (k = 0; k < 20000; k = k + 1) cycle(1'b1, ($urandom % 3 != 0));
        send(32'h0, 4);
        #1 $display("Hint: reference produced %0d match pulses", ref_matches);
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
