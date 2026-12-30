`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg a;

    wire match_ref;
    wire match_dut;

    RefModule u_ref (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_ref)
    );

    TopModule u_dut (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b a=%b | ref=%b dut=%b",
                             $time, rst_n, a, match_ref, match_dut);
                errors++;
            end
        end
    end

    task automatic send_bit(input reg bit_val);
        begin
            a <= bit_val;
            @(posedge clk);
        end
    endtask

    task automatic send_vec9(input [8:0] vec);
        integer k;
        begin
            for (k = 8; k >= 0; k = k - 1) begin
                send_bit(vec[k]);
            end
        end
    endtask

    integer i, mid, b, seed;
    reg [31:0] rval;
    reg [8:0]  pat;

    initial begin
        rst_n <= 1'b0;
        a     <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Test all 8 middle XXX values (000..111)
        for (mid = 0; mid < 8; mid = mid + 1) begin
            send_vec9({3'b011, mid[2:0], 3'b110});
            send_bit(1'b0);
            send_bit(1'b0);
        end

        // 2. Overlapping patterns: offset-3 overlap 011_011_110_110 (matches at bit 8 and bit 11)
        send_vec9(9'b011_011_110);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b0);

        // 3. Offset-8 overlap sharing the 0 between trailing 110 and leading 011: 011_101_110_11_010_110
        send_vec9(9'b011_101_110);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b0);

        // 4. Single-bit near-misses on each of the 6 fixed bits (8,7,6,2,1,0)
        for (b = 0; b < 9; b = b + 1) begin
            if (b < 3 || b > 5) begin
                rst_n <= 1'b0;
                a     <= 1'b0;
                @(posedge clk);
                rst_n <= 1'b1;
                pat = 9'b011_101_110 ^ (9'b1 << b);
                send_vec9(pat);
                send_bit(1'b0);
                send_bit(1'b0);
            end
        end

        // 5. Async reset while match == 1 (at negedge clk)
        send_vec9(9'b011_010_110);
        send_bit(1'b0); // 2nd posedge after last bit -> match becomes 1
        @(negedge clk);
        rst_n <= 1'b0;  // must clear match immediately
        @(posedge clk);
        rst_n <= 1'b1;
        send_bit(1'b0);
        send_bit(1'b0);

        // 6. Async reset right after 9th bit loaded (before match registers latch)
        send_vec9(9'b011_111_110);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        send_bit(1'b0);
        send_bit(1'b0);

        // 7. Random stream with injected patterns
        seed = 32'h2468_ACE1;
        for (i = 0; i < 600; i = i + 1) begin
            rval = $random(seed);
            if ((rval % 35) == 0) begin
                send_vec9({3'b011, rval[10:8], 3'b110});
            end else begin
                send_bit(rval[0]);
            end
        end

        send_bit(1'b0);
        send_bit(1'b0);
        #2 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
